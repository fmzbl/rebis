"""Independent reference models. Ridge is a mesa-style baseline, not a new RLS algorithm."""
import math
import torch
from torch import nn
from torch.nn import functional as F

def ridge_read(q, k, v, weight, regularizer, window=0):
    # All tensors B,T,H,D except weight B,T,H and regularizer H.
    kk = k.unsqueeze(-1) * k.unsqueeze(-2) * weight[..., None, None]
    kv = k.unsqueeze(-1) * v.unsqueeze(-2) * weight[..., None, None]
    gram, cross = kk.cumsum(1), kv.cumsum(1)
    if window and q.shape[1] > window:
        gram = gram - F.pad(gram[:, :-window], (0,0,0,0,0,0,window,0))
        cross = cross - F.pad(cross[:, :-window], (0,0,0,0,0,0,window,0))
    eye = torch.eye(k.shape[-1], device=k.device, dtype=k.dtype)
    gram = gram + regularizer[None,None,:,None,None] * eye
    coeff = torch.linalg.solve(gram, q.unsqueeze(-1))
    return (cross.transpose(-1,-2) @ coeff).squeeze(-1)

def ridge_read_sequential(q,k,v,weight,regularizer,window=0):
    b,t,h,d=k.shape
    gram=k.new_zeros(b,h,d,d); cross=k.new_zeros(b,h,d,d); outputs=[]
    eye=torch.eye(d,device=k.device,dtype=k.dtype)
    for i in range(t):
        gram=gram+weight[:,i,:,None,None]*k[:,i].unsqueeze(-1)*k[:,i].unsqueeze(-2)
        cross=cross+weight[:,i,:,None,None]*k[:,i].unsqueeze(-1)*v[:,i].unsqueeze(-2)
        if window and i>=window:
            j=i-window
            gram=gram-weight[:,j,:,None,None]*k[:,j].unsqueeze(-1)*k[:,j].unsqueeze(-2)
            cross=cross-weight[:,j,:,None,None]*k[:,j].unsqueeze(-1)*v[:,j].unsqueeze(-2)
        solved=torch.linalg.solve(gram+regularizer[None,:,None,None]*eye,q[:,i].unsqueeze(-1))
        outputs.append((cross.transpose(-1,-2)@solved).squeeze(-1))
    return torch.stack(outputs,1)

class Mixer(nn.Module):
    def __init__(self, kind, width=48, heads=4, window=24):
        super().__init__(); self.kind=kind; self.h=heads; self.d=width//heads; self.window=window
        if kind=='gru': self.gru=nn.GRU(width,width,batch_first=True)
        else:
            self.qkv=nn.Linear(width,3*width,bias=False)
            # Short causal convolution follows the same projection in all matrix-memory controls.
            if kind!='transformer':
                self.conv=nn.Conv1d(3*width,3*width,3,padding=2,groups=3*width)
                self.gate=nn.Linear(width,width,bias=False)
                self.rate=nn.Linear(width,heads*(2 if kind=='delta' else 1))
                if kind.startswith('ridge'): self.raw_lambda=nn.Parameter(torch.zeros(heads))
                if kind=='delta':
                    with torch.no_grad(): self.rate.bias[:heads].fill_(3.)
        self.out=nn.Linear(width,width,bias=False)
    def forward(self,x):
        b,t,c=x.shape
        if self.kind=='gru': return self.out(self.gru(x)[0])
        z=self.qkv(x)
        if self.kind!='transformer': z=F.silu(self.conv(z.transpose(1,2))[...,:t].transpose(1,2))
        q,k,v=(a.reshape(b,t,self.h,self.d) for a in z.chunk(3,-1))
        if self.kind=='transformer':
            y=F.scaled_dot_product_attention(q.transpose(1,2),k.transpose(1,2),v.transpose(1,2),is_causal=True).transpose(1,2)
        else:
            q,k=F.normalize(q,dim=-1),F.normalize(k,dim=-1)
            rates=self.rate(x).sigmoid()
            if self.kind.startswith('ridge'):
                lam=F.softplus(self.raw_lambda)+0.05
                y=ridge_read(q,k,v,rates,lam,self.window if self.kind=='ridge_window' else 0)
            elif self.kind=='delta':
                alpha,beta=rates.chunk(2,-1); state=x.new_zeros(b,self.h,self.d,self.d); ys=[]
                for i in range(t):
                    state=state*alpha[:,i,:,None,None]
                    error=v[:,i]-(state@k[:,i].unsqueeze(-1)).squeeze(-1)
                    state=state+beta[:,i,:,None,None]*error.unsqueeze(-1)*k[:,i].unsqueeze(-2)
                    ys.append((state@q[:,i].unsqueeze(-1)).squeeze(-1))
                y=torch.stack(ys,1)
            else: raise ValueError(self.kind)
            y=F.rms_norm(y,(self.d,))*F.silu(self.gate(x).reshape(b,t,self.h,self.d))
        return self.out(y.reshape(b,t,c))

class Block(nn.Module):
    def __init__(self,kind,width,heads,window):
        super().__init__(); self.norm1=nn.LayerNorm(width); self.norm2=nn.LayerNorm(width)
        self.mix=Mixer(kind,width,heads,window)
        self.ff=nn.Sequential(nn.Linear(width,2*width),nn.GELU(),nn.Linear(2*width,width))
    def forward(self,x):
        x=x+self.mix(self.norm1(x)); return x+self.ff(self.norm2(x))

class LanguageModel(nn.Module):
    def __init__(self,kind,width=48,layers=2,heads=4,window=24):
        super().__init__(); self.config=dict(kind=kind,width=width,layers=layers,heads=heads,window=window)
        self.embed=nn.Embedding(256,width); self.blocks=nn.ModuleList([Block(kind,width,heads,window) for _ in range(layers)])
        self.norm=nn.LayerNorm(width); self.output=nn.Linear(width,256,bias=False); self.output.weight=self.embed.weight
        nn.init.normal_(self.embed.weight,std=0.02)
    def forward(self,tokens):
        b,t=tokens.shape; c=self.embed.embedding_dim
        pos=torch.arange(t,device=tokens.device)[:,None]
        freq=torch.exp(torch.arange(0,c,2,device=tokens.device)*(-math.log(10000.)/c))
        pe=torch.stack(((pos*freq).sin(),(pos*freq).cos()),-1).reshape(t,c)
        x=self.embed(tokens)+0.1*pe
        for block in self.blocks: x=block(x)
        return self.output(self.norm(x))
