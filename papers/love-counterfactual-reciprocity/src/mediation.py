"""Preserve two forecasts; weight them by outcomes already observed."""
import math
import torch
from torch import nn
from torch.nn import functional as F
from commitment import rotary


class Block(nn.Module):
    def __init__(self,width,attention=False,bias=0.):
        super().__init__();self.width=width;self.attention=attention
        self.n1=nn.LayerNorm(width);self.n2=nn.LayerNorm(width)
        if attention:self.qkv=nn.Linear(width,3*width,bias=False)
        else:
            self.gru=nn.GRU(width,width,batch_first=True)
            with torch.no_grad():self.gru.bias_ih_l0[width:2*width].fill_(bias)
        self.out=nn.Linear(width,width,bias=False)
        self.ff=nn.Sequential(nn.Linear(width,2*width),nn.GELU(),nn.Linear(2*width,width))

    def forward(self,x):
        z=self.n1(x)
        if self.attention:
            b,t,d=z.shape
            q,k,v=[a.reshape(b,t,4,d//4).transpose(1,2) for a in self.qkv(z).chunk(3,-1)]
            z=F.scaled_dot_product_attention(rotary(q),rotary(k),v,is_causal=True).transpose(1,2).reshape(b,t,d)
        else:z=self.gru(z)[0]
        x=x+self.out(z);return x+self.ff(self.n2(x))

    def step(self,x,state=None):
        z=self.n1(x)
        if self.attention:
            b,d=z.shape;offset=0 if state is None else state[0].shape[-2]
            q,k,v=[a.reshape(b,4,1,d//4) for a in self.qkv(z).chunk(3,-1)]
            q,k=rotary(q,offset),rotary(k,offset)
            if state is not None:k=torch.cat((state[0],k),-2);v=torch.cat((state[1],v),-2)
            state=(k,v);z=F.scaled_dot_product_attention(q,k,v).reshape(b,d)
        else:z,state=self.gru(z[:,None],state);z=z[:,0]
        x=x+self.out(z);return x+self.ff(self.n2(x)),state


def observed_likelihood(expert,x,task):
    """B,T,E predictions; return likelihoods of next *input* observations."""
    if task=='language':
        return expert[:,:-1].gather(-1,x[:,1:,None,None].expand(-1,-1,expert.shape[2],1)).squeeze(-1)
    action=x[:,1:,:4].argmax(-1);y=(x[:,1:,4]+1)/2
    p=expert[:,:-1].gather(-1,action[:,:,None,None].expand(-1,-1,expert.shape[2],1)).squeeze(-1)
    q=.1+.8*p
    return torch.where(y[:,:,None]>0,q.log(),torch.log1p(-q))


def weights(expert,x,task,mode,gate=None):
    if mode=='uniform':return expert.new_full(expert.shape[:3],-math.log(expert.shape[2]))
    if mode=='learned':return gate.log_softmax(-1)
    if mode!='bayes':raise ValueError(mode)
    ll=observed_likelihood(expert,x,task)
    evidence=torch.cat((ll.new_zeros(ll.shape[0],1,ll.shape[-1]),ll.cumsum(1)),1)
    return evidence.log_softmax(-1)


def coalition(expert,task):
    blend=torch.logsumexp(expert,-2)-math.log(2) if task=='language' else expert.mean(-2)
    return torch.cat((expert,blend.unsqueeze(-2)),-2)


class MediationModel(nn.Module):
    def __init__(self,kind,task):
        super().__init__();self.kind=kind;self.task=task;self.dual=kind in ('bayes','uniform','learned')
        self.width=32 if self.dual else (44 if kind=='gru' else 48)
        self.config=dict(kind=kind,task=task);d=self.width;n=2 if self.dual else 1
        self.input=nn.Embedding(256,d) if task=='language' else nn.Linear(5,d)
        if task=='language':nn.init.normal_(self.input.weight,std=.02)
        self.branches=nn.ModuleList(nn.ModuleList(Block(d,kind=='transformer',[-1.,1.][e] if self.dual else 0.) for _ in range(2)) for e in range(n))
        self.norms=nn.ModuleList(nn.LayerNorm(d) for _ in range(n))
        if task=='language':self.bias=nn.Parameter(torch.zeros(n,256))
        else:self.heads=nn.ModuleList(nn.Linear(d,4) for _ in range(n))
        if self.dual:self.gate=nn.Linear(2*d,2)

    def read(self,h,e):
        return F.linear(h,self.input.weight,self.bias[e]).log_softmax(-1) if self.task=='language' else self.heads[e](h).sigmoid()

    def experts(self,x):
        initial=self.input(x);hs=[];out=[]
        for e,branch in enumerate(self.branches):
            h=initial
            for block in branch:h=block(h)
            h=self.norms[e](h);hs.append(h);out.append(self.read(h,e))
        return torch.stack(out,2),(self.gate(torch.cat(hs,-1)) if self.dual else None)

    def combine(self,expert,logw):
        if self.task=='language':return torch.logsumexp(expert+logw[...,None],2)
        return (expert*logw.exp()[...,None]).sum(2)

    def forward(self,x,mode=None,details=False):
        expert,gate=self.experts(x)
        if self.dual:
            use=mode or self.kind
            if use=='coalition':expert=coalition(expert,self.task);use='bayes'
            logw=weights(expert,x,self.task,use,gate)
            out=self.combine(expert,logw)
        else:out=expert[:,:,0];logw=expert.new_zeros(expert.shape[:3])
        return (out,expert,logw) if details else out

    def step(self,x,state=None,mode=None):
        n=len(self.branches);initial=self.input(x);hs=[];pred=[];new=[]
        use=mode or self.kind;count=3 if use=='coalition' else n
        if state is None:old=[[None,None] for _ in range(n)];ev=initial.new_zeros(x.shape[0],count);previous=None
        else:old,ev,previous=state
        if self.dual and previous is not None:
            if use=='coalition':previous=coalition(previous,self.task)
            assert ev.shape[-1]==count,'Do not change mediation mode inside a running state.'
            if self.task=='language':ll=previous.gather(-1,x[:,None,None].expand(-1,count,1)).squeeze(-1)
            else:
                a=x[:,:4].argmax(-1);q=.1+.8*previous.gather(-1,a[:,None,None].expand(-1,count,1)).squeeze(-1)
                ll=torch.where(x[:,4,None]>0,q.log(),torch.log1p(-q))
            ev=ev+ll
        for e,branch in enumerate(self.branches):
            h=initial;s=[]
            for block,prior in zip(branch,old[e]):h,next_state=block.step(h,prior);s.append(next_state)
            new.append(s);h=self.norms[e](h);hs.append(h);pred.append(self.read(h,e))
        expert=torch.stack(pred,1)
        if self.dual:
            lw=ev.log_softmax(-1) if use in ['bayes','coalition'] else (self.gate(torch.cat(hs,-1)).log_softmax(-1) if use=='learned' else torch.full_like(ev,-math.log(n)))
            proposals=coalition(expert,self.task) if use=='coalition' else expert
            out=self.combine(proposals[:,None],lw[:,None])[:,0]
        else:out=expert[:,0]
        return out,(new,ev,expert)


def target_loss(pred,data,task):
    if task=='language':return -pred.gather(-1,data[...,None]).mean()
    q=.1+.8*pred.gather(-1,data['next_action'][...,None]).squeeze(-1)
    return F.binary_cross_entropy(q,data['next_report'])


def objective(model,x,target):
    out,expert,_=model(x,details=True);loss=target_loss(out,target,model.task)
    if model.dual:loss=.9*loss+.1*torch.stack([target_loss(expert[:,:,e],target,model.task) for e in range(2)]).mean()
    return loss
