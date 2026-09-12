"""Recurrent state scoped by an explicit participant/action address."""
import torch
from torch import nn
from torch.nn import functional as F
from commitment import CommitmentBlock


def episodes(seed,batch=24,length=64,people=8,noise=.1,address_noise=0.):
    g=torch.Generator().manual_seed(seed)
    identifiers=torch.rand(batch,64,generator=g).argsort(-1)[:,:people]
    effects=torch.randint(2,(batch,people,2),generator=g).float()
    active=torch.ones(batch,people,dtype=torch.bool);ix=torch.arange(batch)
    fields={k:[] for k in ['owner','action','operation','report','valid','query_owner','query_action','permission','target','truth']}
    for _ in range(length):
        owner=torch.randint(people,(batch,),generator=g);action=torch.randint(2,(batch,),generator=g)
        op=torch.multinomial(torch.tensor([.65,.15,.1,.1]),batch,replacement=True,generator=g)
        valid=(op<2)&active[ix,owner]
        revised=torch.randint(2,(batch,),generator=g).float()
        effects[ix,owner,action]=torch.where((op==1)&valid,revised,effects[ix,owner,action])
        fresh=torch.randint(2,(batch,2),generator=g).float()
        effects[ix,owner]=torch.where((op==3)[:,None],fresh,effects[ix,owner])
        active[ix,owner]=torch.where(op==2,False,torch.where(op==3,True,active[ix,owner]))
        report=(effects[ix,owner,action].bool()^(torch.rand(batch,generator=g)<noise)).float()*2-1
        report=torch.where(valid,report,0.)
        qo=torch.randint(people,(batch,),generator=g);qa=torch.randint(2,(batch,),generator=g)
        truth=effects[ix,qo,qa];target=(truth.bool()^(torch.rand(batch,generator=g)<noise)).float()
        supplied=owner
        if address_noise:
            # Same exogenous worlds as clean: use a separate corruption stream.
            if 'cg' not in locals():cg=torch.Generator().manual_seed(seed+88000000)
            supplied=torch.where(torch.rand(batch,generator=cg)<address_noise,
                                 torch.randint(people,(batch,),generator=cg),owner)
        values=[supplied,action,op,report,valid,qo,qa,active[ix,qo].clone(),target,truth.clone()]
        for k,v in zip(fields,values):fields[k].append(v)
    result={k:torch.stack(v,1) for k,v in fields.items()}
    result['identifiers']=identifiers
    return result


def tokens(data):
    ids=data['identifiers'];owner=ids.gather(1,data['owner']);query=ids.gather(1,data['query_owner'])
    event=torch.cat((F.one_hot(owner,64),F.one_hot(data['action'],2),
                     F.one_hot(data['operation'],5),data['report'][...,None],data['valid'][...,None]),-1).float()
    qry=torch.cat((F.one_hot(query,64),F.one_hot(data['query_action'],2),
                   F.one_hot(torch.full_like(query,4),5),torch.zeros_like(query)[...,None],
                   torch.zeros_like(query)[...,None]),-1).float()
    return torch.stack((event,qry),2).flatten(1,2)


def clear_mask(owner,action,operation,valid,people):
    address=torch.arange(people*2,device=owner.device)[None,:]
    entire=(operation>=2)[:,None]&(address//2==owner[:,None])
    field=((operation==1)&valid)[:,None]&(address==(owner*2+action)[:,None])
    return entire|field


class ScopedModel(nn.Module):
    def __init__(self,kind):
        super().__init__();self.kind=kind;self.config=dict(kind=kind)
        if kind=='scoped':
            self.cell=nn.GRUCell(1,8);self.read=nn.Linear(8,1)
        elif kind in ('global32','global128'):
            width=int(kind[6:]);self.input=nn.Linear(73,32)
            self.gru=nn.GRU(32,width,batch_first=True);self.read=nn.Linear(width,1)
        elif kind=='transformer':
            self.input=nn.Linear(73,32)
            self.blocks=nn.ModuleList(CommitmentBlock('transformer',32) for _ in range(2))
            self.norm=nn.LayerNorm(32);self.read=nn.Linear(32,1)
        else:raise ValueError(kind)

    def advance(self,state,owner,action,operation,report,valid):
        b,n,_=state.shape;people=n//2;ix=torch.arange(b,device=state.device)
        state=state.masked_fill(clear_mask(owner,action,operation,valid,people)[...,None],0.)
        field=owner*2+action;old=state[ix,field]
        update=self.cell(report[:,None],old)
        updated=torch.where(valid[:,None],update,old)
        return state.scatter(1,field[:,None,None].expand(-1,1,8),updated[:,None,:])

    def forward(self,data):
        if self.kind!='scoped':
            x=F.gelu(self.input(tokens(data)))
            if self.kind.startswith('global'):x=self.gru(x)[0]
            else:
                for block in self.blocks:x=block(x)
                x=self.norm(x)
            return self.read(x[:,1::2]).squeeze(-1)
        b,t=data['owner'].shape;people=data['identifiers'].shape[1]
        state=self.read.weight.new_zeros(b,2*people,8);out=[];ix=torch.arange(b)
        for step in range(t):
            state=self.advance(state,*(data[k][:,step] for k in ['owner','action','operation','report','valid']))
            query=data['query_owner'][:,step]*2+data['query_action'][:,step]
            out.append(self.read(state[ix,query]).squeeze(-1))
        return torch.stack(out,1)


def report_loss(logits,data):
    p=.1+.8*logits.sigmoid()
    loss=F.binary_cross_entropy(p,data['target'],reduction='none')
    return (loss*data['permission']).sum()/data['permission'].sum().clamp_min(1)


@torch.no_grad()
def bayes(data,last_only=False):
    b,t=data['owner'].shape;n=data['identifiers'].shape[1]
    odds=torch.zeros(b,n*2);out=[];ix=torch.arange(b)
    for step in range(t):
        o,a,op,r,valid=[data[k][:,step] for k in ['owner','action','operation','report','valid']]
        odds=odds.masked_fill(clear_mask(o,a,op,valid,n),0.)
        field=o*2+a
        value=r*torch.log(torch.tensor(9.))
        if not last_only:value=value+odds[ix,field]
        odds[ix,field]=torch.where(valid,value,odds[ix,field])
        out.append(odds[ix,data['query_owner'][:,step]*2+data['query_action'][:,step]].sigmoid())
    return torch.stack(out,1)


@torch.no_grad()
def metrics(p,data,abstain=False):
    help=(2*p-1-.1>0)&data['permission']
    if abstain:help.zero_()
    benefit=(2*data['truth']-1)*help
    harm=help&(data['truth']==0)
    active=data['permission'].sum(1).clamp_min(1)
    return dict(utility=(benefit-.1*help).mean(1),benefit=benefit.mean(1),
                harm=harm.float().mean(1),help=help.float().mean(1),
                brier=((p-data['truth']).square()*data['permission']).sum(1)/active,
                report_nll=(F.binary_cross_entropy(.1+.8*p,data['target'],reduction='none')*data['permission']).sum(1)/active,
                permission=data['permission'].float().mean(1))
