"""Classical interpolated byte n-gram reference; validation-selected smoothing."""
import collections, json, math, pathlib, time
ROOT=pathlib.Path(__file__).resolve().parents[1]
def fit(data,max_order=5):
    counts=[collections.defaultdict(collections.Counter) for _ in range(max_order)]
    for i,y in enumerate(data):
        for length in range(min(i,max_order-1)+1):
            counts[length][data[i-length:i]][y]+=1
    return [(dict(c),{k:sum(v.values()) for k,v in c.items()}) for c in counts]
def score(data,tables,order,alpha,limit=0):
    starts=list(range(0,len(data)-96,96))
    if limit and len(starts)>limit:
        # Equivalent to torch.linspace(...).long() for these lengths.
        starts=[starts[int(i*(len(starts)-1)/(limit-1))] for i in range(limit)]
    loss=0.; n=0
    for s in starts:
        for t in range(96):
            i=s+t+1; y=data[i]; unigram,total=tables[0]
            p=(unigram[b''][y]+.01)/(total[b'']+2.56)
            for length in range(1,min(order-1,t+1)+1):
                ctx=data[i-length:i]; counts,totals=tables[length]; c=counts.get(ctx)
                if c is not None: p=(c[y]+alpha*p)/(totals[ctx]+alpha)
            loss-=math.log2(p); n+=1
    return loss/n
if __name__=='__main__':
    raw=(ROOT/'data/shakespeare.txt').read_bytes(); n=len(raw); tick=time.perf_counter(); tables=fit(raw[:int(.8*n)])
    val=raw[int(.8*n):int(.9*n)]; test=raw[int(.9*n):]
    tuning=[dict(order=o,alpha=a,validation_bpb=score(val,tables,o,a,128)) for o in [3,4,5] for a in [1.,5.,20.]]
    best=min(tuning,key=lambda r:r['validation_bpb']); result=dict(best=best,test_bpb=score(test,tables,best['order'],best['alpha']),tuning=tuning,seconds=time.perf_counter()-tick)
    (ROOT/'results/ngram.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2))
