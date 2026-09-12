"""Reproducible whole-model comparison on disjoint Rebis source files."""
import argparse
import hashlib
import json
import math
import time
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from network import SequenceModel,sample

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parents[1]


class Corpus:
    def __init__(self,length=96):
        self.files={s:[] for s in ['train','validation','test']}
        for entry in json.loads((ROOT/'corpus.json').read_text())['files']:
            raw=(REPO/entry['path']).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==entry['sha256'],entry['path']
            self.files[entry['split']].append((entry['path'],torch.tensor(list(raw),dtype=torch.long)))
        data=[];starts=[];offset=0
        for _,values in self.files['train']:
            if len(values)>length:
                starts.append(torch.arange(len(values)-length)+offset)
            data.append(values);offset+=len(values)
        self.training=torch.cat(data);self.starts=torch.cat(starts);self.length=length

    def batch(self,generator,size=12):
        start=self.starts[torch.randint(len(self.starts),(size,),generator=generator)]
        values=self.training[start[:,None]+torch.arange(self.length+1)[None,:]]
        return values[:,:-1],values[:,1:]

    @torch.no_grad()
    def evaluate(self,model,split):
        model.eval();total=correct=count=0;per_file=[]
        for name,values in self.files[split]:
            starts=list(range(0,len(values)-self.length,self.length))
            file_loss=file_count=0
            for pos in range(0,len(starts),24):
                start=torch.tensor(starts[pos:pos+24])
                v=values[start[:,None]+torch.arange(self.length+1)[None,:]]
                logits,_=model(v[:,:-1]);y=v[:,1:]
                loss=F.cross_entropy(logits.flatten(0,1),y.flatten(),reduction='sum').item()
                file_loss+=loss;file_count+=y.numel();correct+=(logits.argmax(-1)==y).sum().item()
            if file_count:per_file.append(dict(path=name,nll=file_loss/file_count,tokens=file_count))
            total+=file_loss;count+=file_count
        return dict(nll=total/count,bits_per_byte=total/count/math.log(2),accuracy=correct/count,tokens=count,files=per_file)


def train(method,seed,steps):
    torch.set_num_threads(1);torch.manual_seed(7300+seed)
    corpus=Corpus();generator=torch.Generator().manual_seed(9100+seed)
    model=SequenceModel(method);optimizer=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.01)
    start=time.perf_counter();history=[]
    for step in range(steps):
        lr=.003*min(1,(step+1)/20)*(.1+.9*(1+math.cos(math.pi*step/steps))/2)
        for group in optimizer.param_groups:group['lr']=lr
        x,y=corpus.batch(generator);model.train();logits,_=model(x)
        loss=F.cross_entropy(logits.flatten(0,1),y.flatten());optimizer.zero_grad();loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1,error_if_nonfinite=True);optimizer.step()
        if step==0 or (step+1)%100==0 or step+1==steps:
            row=dict(step=step+1,nll=loss.item(),gradient_norm=float(norm),seconds=time.perf_counter()-start)
            history.append(row);print(json.dumps(dict(method=method,seed=seed,**row)),flush=True)
    elapsed=time.perf_counter()-start;model.eval()
    record=dict(method=method,seed=seed,steps=steps,parameters=sum(p.numel() for p in model.parameters()),training_targets=steps*12*96,
                training_seconds=elapsed,history=history,validation=corpus.evaluate(model,'validation'),test=corpus.evaluate(model,'test'))
    with torch.no_grad():
        x,_=corpus.batch(torch.Generator().manual_seed(202));x=x[:2]
        full,_=model(x);altered=x.clone();altered[:,48:]=(altered[:,48:]+17)%256
        record['causality_error']=(full[:,:48]-model(altered)[0][:,:48]).abs().max().item()
        if method!='transformer':
            first,state=model(x[:,:31]);last,_=model(x[:,31:],state)
            record['chunk_error']=(torch.cat([first,last],1)-full).abs().max().item()
        if method in ['product','average']:
            record['scan_error']=(model(x,sequential=True)[0]-full).abs().max().item()
    record['sample']=sample(model)
    output=ROOT/'sequence_runs';output.mkdir(exist_ok=True)
    torch.save(dict(method=method,seed=seed,steps=steps,state_dict=model.state_dict()),output/f'{method}-{seed}.pt')
    (output/f'{method}-{seed}.json').write_text(json.dumps(record,indent=2)+'\n')
    print('FINISHED',json.dumps({k:record[k] for k in ['method','seed','validation','test']}),flush=True)


def summary():
    from scipy.stats import t
    rows=[json.loads(p.read_text()) for p in sorted((ROOT/'sequence_runs').glob('*.json'))]
    result=dict(runs=rows,summary={},torch_version=torch.__version__,source_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['network.py','train_sequence.py']})
    for method in sorted({r['method'] for r in rows}):
        result['summary'][method]={}
        for split in ['validation','test']:
            values=np.array([r[split]['bits_per_byte'] for r in rows if r['method']==method])
            result['summary'][method][split]=dict(mean=float(values.mean()),n=len(values),ci95_half=float(t.ppf(.975,len(values)-1)*values.std(ddof=1)/np.sqrt(len(values))) if len(values)>1 else None)
    (ROOT/'sequence_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result['summary'],indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--method',choices=['product','average','gru','transformer'],default='product')
    p.add_argument('--seed',type=int,default=0);p.add_argument('--steps',type=int,default=800);p.add_argument('--summary',action='store_true');a=p.parse_args()
    if a.summary:summary()
    else:train(a.method,a.seed,a.steps)
