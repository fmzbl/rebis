"""Love Is All YOU Need: a bounded-commitment recurrent byte language model.

The mediator bounds drift of retained internal predictions, not human welfare.
No token-to-token attention is used by LoveLM or its delta ablation.
"""
import math
from typing import Optional
import torch
from torch import nn
from torch.nn import functional as F


def admissible_fraction(memory, proposal, keys, targets, active, budget):
    """Largest alpha in [0,1] preserving every active quadratic promise.

    Loss is mean squared residual / 2. Current memory must be feasible.
    Tensors have batch, head, bank, feature axes as appropriate.
    """
    error = keys @ memory - targets
    change = keys @ proposal
    aa = change.square().mean(-1) / 2
    bb = (error * change).mean(-1)
    room = (budget - error.square().mean(-1) / 2).clamp_min(0)
    disc = (bb.square() + 4 * aa * room).clamp_min(1e-20).sqrt()
    root = torch.where(bb >= 0, 2 * room / (disc + bb).clamp_min(1e-20),
                       (disc - bb) / (2 * aa).clamp_min(1e-20))
    # A zero change is unconstrained, and absent promises cannot constrain it.
    bound = torch.where((aa < 1e-20) | (~active), torch.ones_like(root), root)
    return bound.clamp(0, 1).amin(-1)


def route_proposal(proposal, keys, active, resistance=.01):
    """Minimize distance to a proposal plus protected-read displacement penalty.

    Woodbury form of (I + A.T @ A / resistance)^-1 @ proposal.
    This soft routing is followed by the exact admissibility filter.
    """
    a=keys*active[...,None]
    gram=a@a.transpose(-1,-2)+resistance*torch.eye(a.shape[-2],device=a.device,dtype=a.dtype)
    return proposal-a.transpose(-1,-2)@torch.linalg.solve(gram,a@proposal)


class CommitmentLedger:
    """Durable identified promises for a single matrix; explicit release/revision.

    This interface snapshots achieved predictions and never infers consent.
    Releasing a promise removes its constraint, not its historical influence.
    """
    def __init__(self, matrix, capacity=32):
        self.matrix=matrix.clone()
        self.capacity=capacity
        self.promises={}

    def promise(self, identity, key, budget=.01):
        key=torch.as_tensor(key,dtype=self.matrix.dtype,device=self.matrix.device)
        if key.shape!=(self.matrix.shape[0],) or not torch.isfinite(key).all() or budget<=0 or not math.isfinite(budget):
            raise ValueError('finite compatible key and positive budget required')
        if identity in self.promises:
            raise ValueError('release the existing promise explicitly before revising it')
        if len(self.promises)>=self.capacity:raise ValueError('commitment ledger full')
        self.promises[identity]=(key.clone(),(key@self.matrix).clone(),float(budget))

    def release(self,identity):
        del self.promises[identity]

    def propose(self,delta,reroute=False):
        delta=torch.as_tensor(delta,dtype=self.matrix.dtype,device=self.matrix.device)
        if delta.shape!=self.matrix.shape or not torch.isfinite(delta).all():raise ValueError('invalid proposal')
        if self.promises:
            keys,targets,budgets=zip(*self.promises.values())
            k,v=torch.stack(keys),torch.stack(targets)
            active=torch.ones(len(k),dtype=torch.bool,device=k.device)
            budget=k.new_tensor(budgets)
            if reroute:delta=route_proposal(delta,k,active)
            alpha=admissible_fraction(self.matrix,delta,k,v,active,budget)
        else:alpha=delta.new_tensor(1.)
        self.matrix=self.matrix+alpha*delta
        return float(alpha)

    def losses(self):
        return {identity:float((k@self.matrix-v).square().mean()/2)
                for identity,(k,v,_) in self.promises.items()}


class CommitmentBlock(nn.Module):
    def __init__(self, width=64, heads=4, key_dim=8, slots=4, budget=.01,
                 mode='care', stride=4):
        super().__init__()
        self.width, self.heads, self.d = width, heads, key_dim
        self.slots, self.budget, self.mode, self.stride = slots, budget, mode, stride
        self.norm = nn.LayerNorm(width)
        self.conv = nn.Conv1d(width, width, 3, groups=width)
        self.qkv = nn.Linear(width, heads * key_dim * 3)
        self.gates = nn.Linear(width, heads * 4)
        self.readout = nn.Linear(heads * key_dim * 2, width)
        self.ffnorm = nn.LayerNorm(width)
        self.ff = nn.Sequential(nn.Linear(width, width * 2), nn.GELU(), nn.Linear(width * 2, width))

    def initial_state(self, x):
        b = x.shape[0]; h, d, m = self.heads, self.d, self.slots
        return dict(p=x.new_zeros(b,h,d,d), u=x.new_zeros(b,h,d,d),
                    keys=x.new_zeros(b,h,m,d), targets=x.new_zeros(b,h,m,d),
                    active=torch.zeros(b,h,m,dtype=torch.bool,device=x.device),
                    conv=x.new_zeros(b,2,self.width), position=0)

    def forward(self, x, state=None, record=False):
        if state is None: state = self.initial_state(x)
        z = self.norm(x)
        joined = torch.cat([state['conv'], z], 1)
        features = F.silu(self.conv(joined.transpose(1,2)).transpose(1,2))
        q, k, v = self.qkv(features).reshape(*x.shape[:2],self.heads,3*self.d).chunk(3,-1)
        q, k, v = F.normalize(q,dim=-1), F.normalize(k,dim=-1), v.tanh()
        gate = self.gates(features).reshape(*x.shape[:2], self.heads, 4).sigmoid()
        p, u, ak, av, active = [state[n] for n in ['p','u','keys','targets','active']]
        reads, fractions, violations = [], [], []
        for t in range(x.shape[1]):
            kt, vt = k[:,t], v[:,t]
            beta_p, beta_u, gamma_p, gamma_u = gate[:,t].unbind(-1)
            dp = p * (.95 + .05*gamma_p)[...,None,None]
            du = u * (.5 + .5*gamma_u)[...,None,None]
            ep = vt - (kt.unsqueeze(-2) @ dp).squeeze(-2)
            eu = vt - (kt.unsqueeze(-2) @ du).squeeze(-2)
            candidate = dp + beta_p[...,None,None] * kt.unsqueeze(-1) * ep.unsqueeze(-2)
            delta = candidate - p
            if self.mode == 'routed':
                delta=route_proposal(delta,ak,active)
            if self.mode in ['care','routed']:
                alpha = admissible_fraction(p, delta, ak, av, active, self.budget)
            elif self.mode == 'damped':
                alpha = torch.full_like(beta_p, .5)
            else:
                alpha = torch.ones_like(beta_p)
            p = p + alpha[...,None,None] * delta
            u = du + beta_u[...,None,None] * kt.unsqueeze(-1) * eu.unsqueeze(-2)
            if record:
                fractions.append(alpha.detach())
                loss = (ak @ p - av).square().mean(-1)/2
                violations.append(torch.where(active,(loss-self.budget).clamp_min(0),0).detach())
            # A promise preserves an achieved prediction, not an asserted truth.
            position = state['position'] + t
            if position % self.stride == 0:
                slot = (position // self.stride) % self.slots
                mask = F.one_hot(torch.tensor(slot,device=x.device), self.slots).to(x.dtype)
                mask = mask[None,None,:,None]
                ak = ak*(1-mask) + kt.unsqueeze(-2)*mask
                achieved = (kt.unsqueeze(-2) @ p).squeeze(-2)
                av = av*(1-mask) + achieved.unsqueeze(-2)*mask
                active = active | mask.squeeze(-1).bool()
            rp = (q[:,t].unsqueeze(-2) @ p).squeeze(-2)
            ru = (q[:,t].unsqueeze(-2) @ u).squeeze(-2)
            reads.append(torch.cat([rp,ru],-1).flatten(-2))
        x = x + self.readout(torch.stack(reads,1))
        x = x + self.ff(self.ffnorm(x))
        new_state = dict(p=p,u=u,keys=ak,targets=av,active=active,
                         conv=joined[:,-2:],position=state['position']+x.shape[1])
        stats = None
        if record:
            aa = torch.stack(fractions)
            stats = dict(mean_alpha=aa.mean().item(), limited_fraction=(aa<.999).float().mean().item(),
                         max_violation=torch.stack(violations).max().item())
        return x, new_state, stats


class LoveLM(nn.Module):
    def __init__(self, width=64, layers=2, mode='care', budget=.01):
        super().__init__()
        self.config = dict(width=width,layers=layers,mode=mode,budget=budget)
        self.embedding = nn.Embedding(256,width)
        self.blocks = nn.ModuleList([CommitmentBlock(width=width,mode=mode,budget=budget) for _ in range(layers)])
        self.norm = nn.LayerNorm(width)
        self.head = nn.Linear(width,256,bias=False)

    def forward(self, tokens, state=None, record=False):
        x = self.embedding(tokens)
        states, stats = [], []
        for i,block in enumerate(self.blocks):
            x, s, info = block(x,None if state is None else state[i],record)
            states.append(s); stats.append(info)
        return self.head(self.norm(x)), states, stats


class TransformerLM(nn.Module):
    def __init__(self, width=64, layers=2):
        super().__init__()
        self.config = dict(width=width,layers=layers)
        self.embedding=nn.Embedding(256,width)
        layer=nn.TransformerEncoderLayer(width,4,width*2,dropout=0,batch_first=True,norm_first=True,activation='gelu')
        self.blocks=nn.TransformerEncoder(layer,layers,enable_nested_tensor=False)
        self.norm=nn.LayerNorm(width);self.head=nn.Linear(width,256,bias=False)

    def forward(self,tokens,state=None,record=False):
        x=self.embedding(tokens);length=tokens.shape[1]
        position=torch.arange(length,device=x.device,dtype=x.dtype)[:,None]
        frequencies=torch.exp(torch.arange(0,x.shape[-1],2,device=x.device,dtype=x.dtype)*(-math.log(10000)/x.shape[-1]))
        pe=torch.zeros_like(x[0]);pe[:,0::2]=(position*frequencies).sin();pe[:,1::2]=(position*frequencies).cos()
        mask=torch.ones(length,length,dtype=torch.bool,device=x.device).triu(1)
        return self.head(self.norm(self.blocks(x+pe,mask=mask))),None,[]


def build(method):
    return TransformerLM() if method=='transformer' else LoveLM(mode=method)


@torch.no_grad()
def generate(model,prompt='ROMEO:',length=200,temperature=.8,seed=7):
    generator=torch.Generator(device='cpu').manual_seed(seed)
    ids=torch.tensor([list(prompt.encode('utf-8'))],dtype=torch.long)
    output=ids[0].tolist();state=None
    for i in range(length):
        if isinstance(model,LoveLM):
            logits,state,_=model(ids if i==0 else ids[:,-1:],state)
        else:
            logits,_,_=model(ids[:,-64:])
        next_id=torch.multinomial((logits[0,-1]/temperature).softmax(-1),1,generator=generator).item()
        output.append(next_id);ids=torch.tensor([output],dtype=torch.long)
    return bytes(output).decode('utf-8',errors='replace')
