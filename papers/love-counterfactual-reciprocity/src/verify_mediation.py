"""Causality, serial inference and exact mixture identity."""
import json,math,pathlib
import torch
from mediation import MediationModel,weights,observed_likelihood,objective
from care import episodes
ROOT=pathlib.Path(__file__).resolve().parents[1]


def main():
    torch.set_num_threads(1);torch.manual_seed(11400000);rows=[]
    for task in ['language','care']:
        d=episodes(11400001,2,17)
        x=torch.randint(256,(2,17)) if task=='language' else d['x']
        target=torch.randint(256,(2,17)) if task=='language' else d
        for kind in ['bayes','uniform','learned','gru','transformer','coalition']:
            m=MediationModel('bayes' if kind=='coalition' else kind,task).double();xx=x if task=='language' else x.double()
            kw=dict(mode='coalition') if kind=='coalition' else {}
            yy=target if task=='language' else {k:v.double() if v.is_floating_point() else v for k,v in target.items()}
            loss=objective(m,xx,yy);loss.backward()
            used=[p for name,p in m.named_parameters() if kind=='learned' or not name.startswith('gate.')]
            assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in used)
            with torch.no_grad():
                full,e,lw=m(xx,details=True,**kw);out=[];state=None
                for t in range(17):v,state=m.step(xx[:,t],state,**kw);out.append(v)
                error=float((full-torch.stack(out,1)).abs().max());assert error<1e-9
                changed=xx.clone()
                if task=='language':changed[:,10:]=(changed[:,10:]+1)%256
                else:changed[:,10:,4]*=-1
                future=float((full[:,:10]-m(changed,**kw)[:,:10]).abs().max());assert future<1e-10
                normalization=float((full.exp().sum(-1)-1).abs().max()) if task=='language' else float(((full<0)|(full>1)).sum())
                assert normalization<1e-10
                identity=None;serial=None
                if kind in ['bayes','coalition']:
                    count=e.shape[2]
                    ll=observed_likelihood(e,xx,task);v=e.new_zeros(2,count);weights_serial=[v.log_softmax(-1)]
                    for t in range(16):v=v+ll[:,t];weights_serial.append(v.log_softmax(-1))
                    serial=float((lw-torch.stack(weights_serial,1)).abs().max());assert serial<1e-10
                    if task=='language':
                        # Targets consistent with next inputs, plus a genuinely unseen final byte.
                        y=torch.cat((xx[:,1:],target[:,-1:]),1)
                        ell=e.gather(-1,y[:,:,None,None].expand(-1,-1,count,1)).squeeze(-1)
                        mll=full.gather(-1,y[...,None]).squeeze(-1)
                    else:
                        q=.1+.8*e.gather(-1,d['next_action'][:,:,None,None].expand(-1,-1,count,1)).squeeze(-1)
                        ell=torch.where(d['next_report'][:,:,None]>0,q.log(),torch.log1p(-q))
                        qmix=.1+.8*full.gather(-1,d['next_action'][...,None]).squeeze(-1)
                        mll=torch.where(d['next_report']>0,qmix.log(),torch.log1p(-qmix))
                    exact=torch.logsumexp(ell.sum(1)-math.log(count),-1)
                    identity=float((mll.sum(1)-exact).abs().max());assert identity<1e-9
                    assert ((-mll.sum(1))-(-ell.sum(1)).min(-1).values <=math.log(count)+1e-9).all()
            rows.append(dict(task=task,kind=kind,parameters=sum(p.numel() for p in m.parameters()),stream_error=error,future_error=future,normalization_error=normalization,identity_error=identity,serial_weight_error=serial))
    # Agreement cannot improve a distinct belief's own expected proper loss.
    p=torch.tensor([.9,.1],dtype=torch.float64);q=torch.tensor([.1,.9],dtype=torch.float64);r=(p+q)/2
    penalty=float((p*(p/r).log()).sum());assert penalty>0
    result=dict(models=rows,agreement_excess_log_loss=penalty,uniform_byte_expectation=math.log2(256))
    (ROOT/'results/mediation_verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))


if __name__=='__main__':main()
