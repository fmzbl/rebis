"""Validation-selected refinements; original models and records stay intact."""
import argparse
import hashlib
import json
import math
import time
from pathlib import Path
import torch
from torch import nn
from torch.nn import functional as F
from network import SequenceModel,scan_evidence,sequential_evidence,sample
from train_sequence import Corpus

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'refinement_runs'


class ReadoutMixer(nn.Module):
    """Reuse the exact initial parameters; change readout and optional gate bias."""
    def __init__(self,base,variant):
        super().__init__()
        self.factors,self.states=base.factors,base.states
        self.evidence,self.reset=base.evidence,base.reset
        self.transition,self.prior=base.transition,base.prior
        self.output=base.output
        self.log_readout=variant in ['log','log_persistent']
        if variant in ['persistent','log_persistent']:
            nn.init.constant_(self.reset.bias,-3.)

    def forward(self,x,state=None,sequential=False):
        batch,length,_=x.shape
        score=3*torch.tanh(self.evidence(x).reshape(batch,length,self.factors,self.states)/3)
        gate=self.reset(x).sigmoid()[...,None,None]
        transition=self.transition.softmax(-1).transpose(-1,-2)[None,None]
        prior=self.prior.softmax(-1)
        predictive=(1-gate)*transition+gate*prior[None,None,:,:,None]
        likelihood=(score-score.amax(-1,keepdim=True)).exp()
        operators=likelihood[...,None]*predictive
        initial=prior[None].expand(batch,-1,-1) if state is None else state
        beliefs=(sequential_evidence if sequential else scan_evidence)(operators,initial)
        if self.log_readout:
            log=beliefs.clamp_min(1e-30).log()
            read=((log-log.mean(-1,keepdim=True))/math.sqrt(self.states)).flatten(-2)
        else:
            read=(beliefs-1/self.states).flatten(-2)*math.sqrt(self.states)
        return self.output(read),beliefs[:,-1].clone()


def make_model(variant):
    if variant in ['product','gru','transformer']:
        return SequenceModel(variant)
    model=SequenceModel('product')
    for block in model.blocks:
        block.mixer=ReadoutMixer(block.mixer,variant)
    return model


def run(variant,seed,phase,steps=800):
    torch.set_num_threads(1);torch.manual_seed(7300+seed)
    model=make_model(variant);corpus=Corpus()
    generator=torch.Generator().manual_seed(9100+seed)
    optimizer=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.01)
    start=time.perf_counter();history=[]
    for step in range(steps):
        lr=.003*min(1,(step+1)/20)*(.1+.9*(1+math.cos(math.pi*step/steps))/2)
        for group in optimizer.param_groups:group['lr']=lr
        x,y=corpus.batch(generator);model.train();logits,_=model(x)
        loss=F.cross_entropy(logits.flatten(0,1),y.flatten())
        optimizer.zero_grad();loss.backward()
        norm=nn.utils.clip_grad_norm_(model.parameters(),1,error_if_nonfinite=True)
        optimizer.step()
        if step==0 or (step+1)%100==0:
            row=dict(step=step+1,nll=loss.item(),gradient_norm=float(norm),seconds=time.perf_counter()-start)
            history.append(row);print(json.dumps(dict(variant=variant,seed=seed,phase=phase,**row)),flush=True)
    elapsed=time.perf_counter()-start;model.eval()
    record=dict(variant=variant,seed=seed,phase=phase,steps=steps,training_targets=steps*12*96,
                parameters=sum(p.numel() for p in model.parameters()),training_seconds=elapsed,
                validation=corpus.evaluate(model,'validation'),history=history,
                source_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest()
                               for n in ['network.py','train_sequence.py','refine_sequence.py']})
    # Pilot runs never read test files for evaluation. Corpus still verifies all hashes.
    if phase=='confirmation':
        record['test']=corpus.evaluate(model,'test')
        record['sample']=sample(model)
    with torch.no_grad():
        x,_=corpus.batch(torch.Generator().manual_seed(182));x=x[:2]
        full,_=model(x)
        if variant!='transformer':
            first,carried=model(x[:,:31]);last,_=model(x[:,31:],carried)
            record['chunk_error']=float((torch.cat([first,last],1)-full).abs().max())
        if variant not in ['gru','transformer']:
            record['scan_error']=float((model(x,sequential=True)[0]-full).abs().max())
    OUT.mkdir(exist_ok=True);path=OUT/f'{phase}-{variant}-{seed}'
    torch.save(dict(variant=variant,seed=seed,steps=steps,state_dict=model.state_dict()),path.with_suffix('.pt'))
    path.with_suffix('.json').write_text(json.dumps(record,indent=2)+'\n')
    print('FINISHED',json.dumps({k:record[k] for k in ['variant','seed','phase','parameters','validation']}),flush=True)


def select():
    variants=['product','log','persistent','log_persistent']
    rows=[json.loads((OUT/f'pilot-{v}-3.json').read_text()) for v in variants]
    assert all('test' not in r for r in rows)
    choice=min(rows,key=lambda r:r['validation']['bits_per_byte'])['variant']
    result=dict(criterion='minimum validation bits per byte at final update, pilot seed 3',
                selected=choice,confirmation_seeds=[4,5,6],confirmation_controls=['product','gru'],
                candidates={r['variant']:r['validation']['bits_per_byte'] for r in rows},
                test_status='not evaluated for pilot candidates; existing earlier test results informed the research question')
    (ROOT/'refinement_selection.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--variant',choices=['product','log','persistent','log_persistent','gru','transformer'],default='log')
    p.add_argument('--seed',type=int,default=3);p.add_argument('--phase',choices=['pilot','confirmation'],default='pilot')
    p.add_argument('--steps',type=int,default=800);p.add_argument('--select',action='store_true');a=p.parse_args()
    if a.select:select()
    else:run(a.variant,a.seed,a.phase,a.steps)
