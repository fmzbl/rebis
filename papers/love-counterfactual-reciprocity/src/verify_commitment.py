"""Check optimization, streaming, causality, derivatives and exact factor deletion."""
import json,pathlib
import torch
from commitment import CommitmentModel,OwnedLedger,mediate,prefix
ROOT=pathlib.Path(__file__).resolve().parents[1]


def main():
    torch.set_num_threads(1);torch.manual_seed(81201)
    results={};r=torch.rand(2,11,3,1,1,dtype=torch.float64)
    z=torch.randn(2,11,3,4,5,dtype=torch.float64)
    state=torch.zeros_like(z[:,0]);serial=[]
    for t in range(11):state=r[:,t]*state+z[:,t];serial.append(state)
    results['scan_error']=float((prefix(r,z)-torch.stack(serial,1)).abs().max())
    k=torch.randn(16,4,dtype=torch.float64);v=torch.randn(16,7,dtype=torch.float64)
    a=k.T@k;b=k.T@v;q=torch.randn(4,dtype=torch.float64)
    m=torch.linalg.lstsq(torch.cat((k,.1**.5*torch.eye(4,dtype=k.dtype))),
                        torch.cat((v,torch.zeros(4,7,dtype=k.dtype)))).solution
    results['augmented_least_squares_error']=float((mediate(a,b,q)-q@m).abs().max())
    # Numerical Jacobian of a genuinely state-dependent solve.
    z=torch.randn(5,3,dtype=torch.float64,requires_grad=True)
    vv=torch.randn(5,2,dtype=torch.float64,requires_grad=True)
    qq=torch.randn(3,dtype=torch.float64,requires_grad=True)
    results['solve_gradcheck']=torch.autograd.gradcheck(lambda z,vv,qq:mediate(z.T@z,z.T@vv,qq),(z,vv,qq))
    results['models']=[]
    for kind in ['full','diagonal','scalar','gru','transformer']:
        model=CommitmentModel(kind,16).double().eval()
        x=torch.randint(0,256,(2,11));whole=model(x);ys=[];state=None
        for t in range(x.shape[1]):y,state=model.step(x[:,t],state);ys.append(y)
        error=float((whole-torch.stack(ys,1)).abs().max().detach())
        changed=x.clone();changed[:,7:]=(changed[:,7:]+13)%256
        future_error=float((model(changed)[:,:7]-whole[:,:7]).abs().max().detach())
        whole.square().mean().backward()
        assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())
        assert error<1e-9 and future_error<1e-9
        results['models'].append(dict(kind=kind,stream_error=error,future_error=future_error))
    ledger=OwnedLedger(4,7)
    for i in range(16):ledger.put(i,i%3,k[i],v[i])
    ledger.put(2,2,k[2],-v[2],2.)
    ledger.withdraw(1)
    retained=OwnedLedger(4,7)
    for i,(owner,kk,vv,ww) in ledger.records.items():retained.put(i,owner,kk,vv,ww)
    results['withdrawal_rebuild_error']=float((ledger.read(q)-retained.read(q)).abs().max())
    assert results['withdrawal_rebuild_error']<1e-10
    # A scalar contextual encoder: v2=x2+x1. Deleting factor1 leaves x1 in v2.
    contaminated=OwnedLedger(1,1);contaminated.put(1,'A',[1.],[2.]);contaminated.put(2,'B',[1.],[3.+2.])
    contaminated.withdraw('A')
    clean=OwnedLedger(1,1);clean.put(2,'B',[1.],[3.])
    results['contextual_subtraction_counterexample']=dict(after_removal=contaminated.read([1.]).item(),
                                                        clean_reencoding=clean.read([1.]).item())
    assert abs(results['contextual_subtraction_counterexample']['after_removal']-
               results['contextual_subtraction_counterexample']['clean_reencoding'])>1.
    (ROOT/'results/commitment_verification.json').write_text(json.dumps(results,indent=2))
    print(json.dumps(results,indent=2))


def trained():
    from train import bytes_data
    torch.set_num_threads(1);results=[]
    x=bytes_data('validation')[:128][None]
    for kind in ['full','diagonal','scalar','gru','transformer']:
        saved=torch.load(ROOT/'checkpoints'/f'commitment_{kind}_s0_n1800.pt',weights_only=False)
        model=CommitmentModel(**saved['config']);model.load_state_dict(saved['model']);model.eval()
        with torch.no_grad():
            whole=model(x);state=None;serial=[]
            for t in range(128):y,state=model.step(x[:,t],state);serial.append(y)
            error=float((whole-torch.stack(serial,1)).abs().max())
        assert error<2e-4,(kind,error)
        def size(value):return sum(size(v) for v in value) if isinstance(value,(tuple,list)) else value.numel()
        results.append(dict(kind=kind,max_logit_error=error,
                            inference_state_scalars_at_length128=size(state)))
    (ROOT/'results/commitment_trained_stream.json').write_text(json.dumps(results,indent=2))
    print(json.dumps(results,indent=2))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--trained',action='store_true')
    if parser.parse_args().trained:trained()
    else:main()
