"""Discounted ridge mediation and an independently addressable evidence ledger."""
import math
import torch
from torch import nn
from torch.nn import functional as F


def prefix(a,b):
    """Inclusive affine doubling scan; input-only scalar a per head."""
    stride=1
    while stride<b.shape[1]:
        b=torch.cat((b[:,:stride],b[:,stride:]+a[:,stride:]*b[:,:-stride]),1)
        a=torch.cat((a[:,:stride],a[:,stride:]*a[:,:-stride]),1)
        stride*=2
    return b


def mediate(a,b,q,kind='full',ridge=.1):
    d=a.shape[-1]
    if kind=='full':
        matrix=a+ridge*torch.eye(d,dtype=a.dtype,device=a.device)
        # Solving for the query avoids solving once for every value coordinate.
        dual=torch.linalg.solve(matrix,q.unsqueeze(-1)).squeeze(-1)
    elif kind=='diagonal':
        dual=q/(ridge+a.diagonal(dim1=-2,dim2=-1))
    elif kind=='scalar':
        dual=q/(ridge+a.diagonal(dim1=-2,dim2=-1).mean(-1,keepdim=True))
    else:raise ValueError(kind)
    return torch.einsum('...k,...kv->...v',dual,b)


class RidgeMixer(nn.Module):
    def __init__(self,kind,width):
        super().__init__();self.kind=kind;self.heads=width//8;self.keydim=4
        self.project=nn.Linear(width,self.heads*(2*self.keydim+16+2))
        self.out=nn.Linear(width,width,bias=False)
        with torch.no_grad():
            self.project.bias.reshape(self.heads,-1)[:,24].fill_(3.)

    def factors(self,x):
        p=self.project(x).reshape(*x.shape[:-1],self.heads,26)
        k=F.normalize(p[...,:4],dim=-1,eps=1e-6)
        q=F.normalize(p[...,4:8],dim=-1,eps=1e-6)
        v=p[...,8:16].tanh();gate=p[...,16:24].sigmoid()
        retain=p[...,24].sigmoid();weight=F.softplus(p[...,25])+1e-4
        return k,q,v,gate,retain,weight

    def forward(self,x):
        k,q,v,gate,retain,weight=self.factors(x)
        aa=weight[...,None,None]*k[..., :,None]*k[...,None,:]
        bb=weight[...,None,None]*k[..., :,None]*v[...,None,:]
        a=prefix(retain[...,None,None],aa)
        b=prefix(retain[...,None,None],bb)
        y=mediate(a,b,q,self.kind)*gate
        return self.out(y.flatten(-2))

    def step(self,x,state=None):
        k,q,v,gate,r,w=self.factors(x)
        aa=w[...,None,None]*k[..., :,None]*k[...,None,:]
        bb=w[...,None,None]*k[..., :,None]*v[...,None,:]
        if state is not None:
            aa=aa+r[...,None,None]*state[0];bb=bb+r[...,None,None]*state[1]
        return self.out((mediate(aa,bb,q,self.kind)*gate).flatten(-2)),(aa,bb)


def rotary(x,start=0):
    length,d=x.shape[-2:]
    freq=10000.**(-torch.arange(0,d,2,device=x.device,dtype=x.dtype)/d)
    theta=torch.arange(start,start+length,device=x.device,dtype=x.dtype)[:,None]*freq
    a,b=x[...,0::2],x[...,1::2]
    return torch.stack((a*theta.cos()-b*theta.sin(),a*theta.sin()+b*theta.cos()),-1).flatten(-2)


class CommitmentBlock(nn.Module):
    def __init__(self,kind,width):
        super().__init__();self.kind=kind;self.width=width
        self.n1=nn.LayerNorm(width);self.n2=nn.LayerNorm(width)
        self.local=nn.Conv1d(width,width,3,groups=width)
        if kind in ('full','diagonal','scalar'):self.mix=RidgeMixer(kind,width)
        elif kind=='gru':
            self.gru=nn.GRU(width,width,batch_first=True);self.out=nn.Linear(width,width,bias=False)
        else:
            self.qkv=nn.Linear(width,3*width,bias=False);self.out=nn.Linear(width,width,bias=False)
        self.ff=nn.Sequential(nn.Linear(width,2*width),nn.GELU(),nn.Linear(2*width,width))

    def forward(self,x):
        z=self.n1(x);z=F.silu(self.local(F.pad(z.transpose(1,2),(2,0))).transpose(1,2))
        if self.kind in ('full','diagonal','scalar'):y=self.mix(z)
        elif self.kind=='gru':y=self.out(self.gru(z)[0])
        else:
            b,t,d=z.shape
            q,k,v=[u.reshape(b,t,4,d//4).transpose(1,2) for u in self.qkv(z).chunk(3,-1)]
            y=self.out(F.scaled_dot_product_attention(rotary(q),rotary(k),v,is_causal=True).transpose(1,2).reshape(b,t,d))
        x=x+y;return x+self.ff(self.n2(x))

    def step(self,x,state=None):
        z=self.n1(x)
        if state is None:history=z.new_zeros(z.shape[0],self.width,2);memory=None
        else:history,memory=state
        window=torch.cat((history,z[...,None]),-1)
        z=F.silu(self.local(window).squeeze(-1));history=window[:,:,1:]
        if self.kind in ('full','diagonal','scalar'):y,memory=self.mix.step(z,memory)
        elif self.kind=='gru':
            y,memory=self.gru(z[:,None],memory);y=self.out(y[:,0])
        else:
            b,d=z.shape;old_length=0 if memory is None else memory[0].shape[-2]
            q,k,v=[u.reshape(b,4,1,d//4) for u in self.qkv(z).chunk(3,-1)]
            q,k=rotary(q,old_length),rotary(k,old_length)
            if memory is not None:k=torch.cat((memory[0],k),-2);v=torch.cat((memory[1],v),-2)
            memory=(k,v)
            y=self.out(F.scaled_dot_product_attention(q,k,v).reshape(b,d))
        x=x+y;return x+self.ff(self.n2(x)),(history,memory)


class CommitmentModel(nn.Module):
    def __init__(self,kind,width=48,layers=2):
        super().__init__();self.config=dict(kind=kind,width=width,layers=layers)
        self.embedding=nn.Embedding(256,width)
        self.blocks=nn.ModuleList(CommitmentBlock(kind,width) for _ in range(layers))
        self.norm=nn.LayerNorm(width);self.bias=nn.Parameter(torch.zeros(256))
        nn.init.normal_(self.embedding.weight,std=.02)

    def forward(self,x):
        h=self.embedding(x)
        for block in self.blocks:h=block(h)
        return F.linear(self.norm(h),self.embedding.weight,self.bias)

    def step(self,x,state=None):
        h=self.embedding(x);new=[]
        if state is None:state=[None]*len(self.blocks)
        for block,old in zip(self.blocks,state):h,s=block.step(h,old);new.append(s)
        return F.linear(self.norm(h),self.embedding.weight,self.bias),new


class OwnedLedger:
    """Exact factor removal for fixed, context-independent supplied records.

    IDs and authority are application inputs. This does not erase influence
    from encoder parameters or downstream/contextual representations.
    """
    def __init__(self,keydim,valuedim,ridge=.1):
        self.a=torch.zeros(keydim,keydim,dtype=torch.float64)
        self.b=torch.zeros(keydim,valuedim,dtype=torch.float64)
        self.records={};self.ridge=ridge

    def remove(self,record_id):
        if record_id not in self.records:return
        owner,k,v,w=self.records.pop(record_id)
        self.a-=w*torch.outer(k,k);self.b-=w*torch.outer(k,v)

    def put(self,record_id,owner,key,value,weight=1.):
        k=torch.as_tensor(key,dtype=torch.float64).detach().clone()
        v=torch.as_tensor(value,dtype=torch.float64).detach().clone()
        if not math.isfinite(weight) or weight<=0 or not torch.isfinite(k).all() or not torch.isfinite(v).all():
            raise ValueError('Finite features and positive finite weight required')
        if k.shape!=(self.a.shape[0],) or v.shape!=(self.b.shape[1],):raise ValueError('Record shape mismatch')
        self.remove(record_id)
        self.records[record_id]=(owner,k,v,float(weight))
        self.a+=weight*torch.outer(k,k);self.b+=weight*torch.outer(k,v)

    def withdraw(self,owner):
        for record_id in list(self.records):
            if self.records[record_id][0]==owner:self.remove(record_id)

    def read(self,query,kind='full'):
        return mediate(self.a,self.b,torch.as_tensor(query,dtype=torch.float64),kind,self.ridge)
