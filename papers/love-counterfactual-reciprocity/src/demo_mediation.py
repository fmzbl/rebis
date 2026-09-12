"""Use the trained recurrent byte model and typed-care model."""
import hashlib,json,pathlib
import torch
from mediation import MediationModel
ROOT=pathlib.Path(__file__).resolve().parents[1]


def load(task):
    n=1200 if task=='language' else 1000
    p=ROOT/'checkpoints'/f'mediation_{task}_bayes_s0_n{n}.pt'
    m=MediationModel('bayes',task);m.load_state_dict(torch.load(p,weights_only=False)['model']);m.eval()
    return m,hashlib.sha256(p.read_bytes()).hexdigest()


@torch.no_grad()
def main():
    torch.set_num_threads(1);torch.manual_seed(11600000)
    language,lsha=load('language');prompt=b'The ';state=None
    for b in prompt:pred,state=language.step(torch.tensor([b]),state)
    output=[]
    for _ in range(96):
        token=torch.multinomial(pred.exp()[0],1);output.append(int(token));pred,state=language.step(token,state)
    care,csha=load('care');state=None;state3=None;trace=[]
    events=[(0,1),(1,-1),(2,1),(3,-1)]*3+[(0,-1),(1,1),(2,-1),(3,1)]*3
    costs=torch.tensor([.2,.2,.2,.2])
    for t,(action,report) in enumerate(events):
        x=torch.zeros(1,5);x[0,action]=1;x[0,4]=report
        pred,state=care.step(x,state)
        pred3,state3=care.step(x,state3,mode='coalition')
        # Every sixth event withholds permission for the highest forecast.
        permission=torch.ones(4,dtype=torch.bool)
        if t%6==5:permission[pred[0].argmax()]=False
        score=(2*pred[0]-1-.5*costs).masked_fill(~permission,-torch.inf)
        value,chosen=score.max(0);assist=bool(value>0)
        trace.append(dict(observed_action=action,report=report,probabilities=pred[0].tolist(),
                          branch_probabilities=state[2][0].tolist(),outcome_weights=state[1][0].softmax(-1).tolist(),
                          three_proposal_probabilities=pred3[0].tolist(),three_proposal_weights=state3[1][0].softmax(-1).tolist(),
                          permission=permission.tolist(),chosen_action=int(chosen) if assist else None,
                          expected_other_benefit=float(2*pred[0,chosen]-1) if assist else 0.,
                          helper_cost=float(costs[chosen]) if assist else 0.))
    # A better score on one observed report need not mean better chosen care.
    q1=.1+.8*.6;q2=.1+.8*.9
    counter=dict(first_forecast=[.6,.2],second_forecast=[.9,.99],true_effects=[1,0],helper_costs=[.2,.2],
                 positive_first_report_nll=[float(-torch.tensor(q1).log()),float(-torch.tensor(q2).log())],
                 chosen_utility=[.9,-1.1])
    out=dict(language=dict(checkpoint_sha256=lsha,prompt=prompt.decode(),generated_bytes=output,
                           generated_text=bytes(output).decode('utf-8',errors='replace')),
             care=dict(checkpoint_sha256=csha,trace=trace),counterexample=counter,
             scope='Separate trained models; byte generation is not instruction following. Care inputs and permission are supplied synthetic values, not parsed human preferences.')
    (ROOT/'results/demo_mediation.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))


if __name__=='__main__':main()
