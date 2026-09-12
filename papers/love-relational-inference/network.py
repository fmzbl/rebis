"""Independent evidence-state sequence models; positive recurrent message passing."""
import math
import torch
from torch import nn
from torch.nn import functional as F


def scan_evidence(operators, initial):
    """All normalized prefix products, with O(log length) sequential stages.

    Operators: [batch,time,factor,state,state]; initial: [batch,factor,state].
    Positive scalar rescaling of a matrix does not change its normalized action.
    """
    products=operators/operators.sum((-2,-1),keepdim=True).clamp_min(1e-30)
    distance=1
    while distance<operators.shape[1]:
        combined=products[:,distance:]@products[:,:-distance]
        combined=combined/combined.sum((-2,-1),keepdim=True).clamp_min(1e-30)
        products=torch.cat([products[:,:distance],combined],1)
        distance*=2
    belief=(products@initial[:,None,...,None]).squeeze(-1)
    return belief/belief.sum(-1,keepdim=True).clamp_min(1e-30)


def sequential_evidence(operators, initial):
    beliefs=[];belief=initial
    for t in range(operators.shape[1]):
        belief=(operators[:,t]@belief.unsqueeze(-1)).squeeze(-1)
        belief=belief/belief.sum(-1,keepdim=True).clamp_min(1e-30)
        beliefs.append(belief)
    return torch.stack(beliefs,1)


class EvidenceMixer(nn.Module):
    def __init__(self,width=48,factors=6,states=8,mode='product'):
        super().__init__()
        self.factors,self.states,self.mode=factors,states,mode
        self.evidence=nn.Sequential(nn.Linear(width,width*2),nn.GELU(),nn.Linear(width*2,factors*states))
        self.reset=nn.Linear(width,factors)
        self.transition=nn.Parameter(3*torch.eye(states).expand(factors,-1,-1).clone())
        self.prior=nn.Parameter(torch.zeros(factors,states))
        self.output=nn.Linear(factors*states,width)

    def forward(self,x,state=None,sequential=False):
        batch,length,_=x.shape
        score=3*torch.tanh(self.evidence(x).reshape(batch,length,self.factors,self.states)/3)
        gate=self.reset(x).sigmoid()[...,None,None]
        transition=self.transition.softmax(-1).transpose(-1,-2)[None,None]
        prior=self.prior.softmax(-1)
        if self.mode=='product':
            predictive=(1-gate)*transition+gate*prior[None,None,:,:,None]
            likelihood=(score-score.amax(-1,keepdim=True)).exp()
            operators=likelihood[...,None]*predictive
        else:
            # Matched averaging control: a stochastic affine update on the simplex.
            operators=(1-gate)*transition+gate*score.softmax(-1)[...,None]
        initial=prior[None].expand(batch,-1,-1) if state is None else state
        beliefs=(sequential_evidence if sequential else scan_evidence)(operators,initial)
        read=(beliefs-1/self.states).flatten(-2)*math.sqrt(self.states)
        # Do not retain the entire prefix tensor through a final-state view.
        return self.output(read),beliefs[:,-1].clone()


class Block(nn.Module):
    def __init__(self,method,width=48):
        super().__init__();self.method=method
        self.norm=nn.LayerNorm(width);self.conv=nn.Conv1d(width,width,3,groups=width)
        if method in ['product','average']:self.mixer=EvidenceMixer(width,mode=method)
        elif method=='gru':self.mixer=nn.GRU(width,width,batch_first=True)
        else:self.mixer=nn.MultiheadAttention(width,4,batch_first=True,dropout=0)
        self.ffnorm=nn.LayerNorm(width)
        self.ff=nn.Sequential(nn.Linear(width,width*2),nn.GELU(),nn.Linear(width*2,width))

    def forward(self,x,state=None,sequential=False):
        normalized=self.norm(x)
        if state is None:history=x.new_zeros(x.shape[0],2,x.shape[-1]);hidden=None
        else:history,hidden=state
        joined=torch.cat([history,normalized],1)
        local=F.silu(self.conv(joined.transpose(1,2)).transpose(1,2))
        if self.method in ['product','average']:y,hidden=self.mixer(local,hidden,sequential)
        elif self.method=='gru':y,hidden=self.mixer(local,hidden)
        else:
            mask=torch.ones(x.shape[1],x.shape[1],device=x.device,dtype=torch.bool).triu(1)
            y,_=self.mixer(local,local,local,attn_mask=mask,need_weights=False);hidden=None
        x=x+y;x=x+self.ff(self.ffnorm(x))
        return x,(joined[:,-2:].clone(),hidden)


class SequenceModel(nn.Module):
    def __init__(self,method,width=48,layers=2):
        super().__init__();self.method=method
        self.embedding=nn.Embedding(256,width)
        self.blocks=nn.ModuleList([Block(method,width) for _ in range(layers)])
        self.norm=nn.LayerNorm(width);self.decoder=nn.Linear(width,256,bias=False)

    def forward(self,tokens,state=None,sequential=False):
        x=self.embedding(tokens)
        if self.method=='transformer':
            pos=torch.arange(x.shape[1],dtype=x.dtype,device=x.device)[:,None]
            frequency=torch.exp(torch.arange(0,x.shape[-1],2,dtype=x.dtype,device=x.device)*(-math.log(10000)/x.shape[-1]))
            pe=torch.zeros_like(x[0]);pe[:,0::2]=(pos*frequency).sin();pe[:,1::2]=(pos*frequency).cos();x=x+pe
        states=[]
        for i,block in enumerate(self.blocks):
            x,s=block(x,None if state is None else state[i],sequential);states.append(s)
        return self.decoder(self.norm(x)),states


@torch.no_grad()
def sample(model,prompt='(~ ',length=180,seed=21):
    generator=torch.Generator().manual_seed(seed)
    tokens=torch.tensor([list(prompt.encode())],dtype=torch.long)
    output=tokens[0].tolist();state=None
    for step in range(length):
        if model.method=='transformer':logits,_=model(tokens[:,-96:])
        else:logits,state=model(tokens if step==0 else tokens[:,-1:],state,sequential=True)
        byte=int(torch.multinomial((logits[0,-1]/.8).softmax(-1),1,generator=generator))
        output.append(byte);tokens=torch.tensor([output],dtype=torch.long)
    return bytes(output).decode('utf-8',errors='replace')
