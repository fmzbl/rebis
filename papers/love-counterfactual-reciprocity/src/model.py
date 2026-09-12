"""Two-state implicit exchange recurrence and independent reference controls."""
import math
import torch
from torch import nn
from torch.nn import functional as F
from protected_memory import ProtectedMemory

def compose(ar,br,al,bl):
    """Right affine map after left affine map; last dimensions are 2x2 / 2."""
    return ar@al,(ar@bl.unsqueeze(-1)).squeeze(-1)+br

def affine_scan(a,b,initial=None):
    # Inclusive doubling scan: O(T log T) reference work, O(log T) stages.
    aa,bb=a,b
    stride=1
    while stride<b.shape[1]:
        right_a,right_b=compose(aa[:,stride:],bb[:,stride:],aa[:,:-stride],bb[:,:-stride])
        aa=torch.cat((aa[:,:stride],right_a),dim=1)
        bb=torch.cat((bb[:,:stride],right_b),dim=1)
        stride*=2
    if initial is not None: bb=bb+(aa@initial[:,None,...,None]).squeeze(-1)
    return bb

def serial_scan(a,b,initial=None):
    state=torch.zeros_like(b[:,0]) if initial is None else initial
    out=[]
    for t in range(b.shape[1]):
        state=(a[:,t]@state.unsqueeze(-1)).squeeze(-1)+b[:,t]; out.append(state)
    return torch.stack(out,1)

def exchange_coefficients(candidate,retain,coupling):
    # Tensors B,T,D,2. Candidate and retained history negotiate through M.
    k,e=coupling.unbind(-1); den=1+k+e
    m=torch.stack((1+e,k,e,1+k),-1).reshape(*den.shape,2,2)/den[...,None,None]
    a=m*retain.unsqueeze(-2)
    b=(m@((1-retain)*candidate).unsqueeze(-1)).squeeze(-1)
    return a,b

def reflection_coefficients(candidate,retain,raw):
    # A gated Householder reflection: known negative-eigenvalue delta algebra.
    strength=raw[...,0].sigmoid(); angle=math.pi*raw[...,1].tanh()
    u=torch.stack((angle.cos(),angle.sin()),-1)
    eye=torch.eye(2,dtype=raw.dtype,device=raw.device)
    m=eye-2*strength[...,None,None]*u.unsqueeze(-1)*u.unsqueeze(-2)
    return m*retain.unsqueeze(-2),(m@((1-retain)*candidate).unsqueeze(-1)).squeeze(-1)

class SequenceMixer(nn.Module):
    def __init__(self,kind,width):
        super().__init__(); self.kind=kind; self.width=width; self.disable_exchange=False
        if kind in ['exchange','independent','reflection']:
            self.project=nn.Linear(width,3*width)
            # Near-independent initial channels, with retention near 0.88.
            with torch.no_grad():
                self.project.bias[width:2*width].fill_(2.)
                self.project.bias[2*width:].fill_(-3.)
        elif kind=='gru': self.rnn=nn.GRU(width,width,batch_first=True)
        elif kind=='transformer': self.qkv=nn.Linear(width,3*width,bias=False)
        self.out=nn.Linear(width,width,bias=False)
    def forward(self,x):
        b,t,c=x.shape
        if self.kind=='gru': y=self.rnn(x)[0]
        elif self.kind=='transformer':
            q,k,v=[z.reshape(b,t,4,c//4).transpose(1,2) for z in self.qkv(x).chunk(3,-1)]
            y=F.scaled_dot_product_attention(q,k,v,is_causal=True).transpose(1,2).reshape(b,t,c)
        else:
            candidate,retain,coupling=self.project(x).chunk(3,-1)
            candidate=candidate.tanh().reshape(b,t,c//2,2)
            retain=retain.sigmoid().reshape(b,t,c//2,2)
            coupling=coupling.reshape(b,t,c//2,2)
            if self.kind=='reflection' and not self.disable_exchange:
                a,z=reflection_coefficients(candidate,retain,coupling)
            else:
                coupling=coupling.sigmoid()
                if self.kind=='independent' or self.disable_exchange: coupling=coupling*0
                a,z=exchange_coefficients(candidate,retain,coupling)
            y=affine_scan(a,z).reshape(b,t,c)
        return self.out(y)
    def step(self,x,previous=None):
        if self.kind=='transformer': raise ValueError('Transformer streaming cache is outside this reference interface')
        if self.kind=='gru':
            y,state=self.rnn(x[:,None,:],previous)
            return self.out(y[:,0]),state
        batch,width=x.shape
        candidate,retain,raw=self.project(x).chunk(3,-1)
        candidate=candidate.tanh().reshape(batch,width//2,2)
        retain=retain.sigmoid().reshape(batch,width//2,2)
        raw=raw.reshape(batch,width//2,2)
        if self.kind=='reflection' and not self.disable_exchange:
            a,b=reflection_coefficients(candidate,retain,raw)
        else:
            coupling=raw.sigmoid()
            if self.kind=='independent' or self.disable_exchange: coupling=coupling*0
            a,b=exchange_coefficients(candidate,retain,coupling)
        state=b if previous is None else (a@previous.unsqueeze(-1)).squeeze(-1)+b
        return self.out(state.reshape(batch,width)),state

class Block(nn.Module):
    def __init__(self,kind,width):
        super().__init__(); self.n1=nn.LayerNorm(width); self.n2=nn.LayerNorm(width)
        self.mix=ProtectedMemory(kind,width) if kind in ['protected','unprotected'] else SequenceMixer(kind,width)
        self.ff=nn.Sequential(nn.Linear(width,2*width),nn.GELU(),nn.Linear(2*width,width))
    def forward(self,x):
        x=x+self.mix(self.n1(x)); return x+self.ff(self.n2(x))

class Model(nn.Module):
    def __init__(self,kind,task,width=48,layers=2):
        super().__init__(); self.config=dict(kind=kind,task=task,width=width,layers=layers); self.task=task
        self.input=nn.Embedding(256,width) if task=='language' else nn.Linear(5,width)
        self.blocks=nn.ModuleList([Block(kind,width) for _ in range(layers)])
        self.norm=nn.LayerNorm(width); self.output=nn.Linear(width,256 if task=='language' else 4,bias=False)
        if task=='language':
            self.output.weight=self.input.weight; nn.init.normal_(self.input.weight,std=.02)
    def forward(self,x):
        y=self.input(x); t=y.shape[1]; c=y.shape[2]
        if self.task=='language' or self.config['kind']=='transformer':
            pos=torch.arange(t,device=y.device)[:,None]
            f=torch.exp(torch.arange(0,c,2,device=y.device)*(-math.log(10000.)/c))
            pe=torch.stack(((pos*f).sin(),(pos*f).cos()),-1).reshape(t,c)
            y=y+.1*pe
        for block in self.blocks: y=block(y)
        return self.output(self.norm(y))
    def ablate_exchange(self,disabled=True):
        for block in self.blocks: block.mix.disable_exchange=disabled
    def ablate_protection(self,disabled=True):
        for block in self.blocks: block.mix.disable_protection=disabled
    def step(self,x,state=None):
        if self.config['kind']=='transformer': raise ValueError('Use forward for the Transformer control')
        if state is None: state=dict(position=0,hidden=[None]*len(self.blocks))
        y=self.input(x); c=y.shape[-1]; position=state['position']
        if self.task=='language':
            f=torch.exp(torch.arange(0,c,2,device=y.device)*(-math.log(10000.)/c))
            pe=torch.stack(((position*f).sin(),(position*f).cos()),-1).reshape(c)
            y=y+.1*pe
        hidden=[]
        for block,old in zip(self.blocks,state['hidden']):
            mixed,new=block.mix.step(block.n1(y),old)
            y=y+mixed; y=y+block.ff(block.n2(y)); hidden.append(new)
        return self.output(self.norm(y)),dict(position=position+1,hidden=hidden)
    def parameters_used(self):
        total=sum(p.numel() for p in self.parameters())
        if self.config['kind']=='independent':
            c=self.config['width']; total-=len(self.blocks)*(c*c+c)
        if self.config['kind']=='unprotected':
            c=self.config['width']; total-=len(self.blocks)*((c//2)*(c+1))
        return total
