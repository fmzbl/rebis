"""Discounted evidence aggregation; independent of protected matrix memory."""
import torch
from torch import nn
from torch.nn import functional as F


def scan(a, b, initial=None):
    """Reference inclusive elementwise affine scan, O(T log T) work."""
    aa, bb = a, b
    stride = 1
    while stride < b.shape[1]:
        right_b = bb[:, stride:] + aa[:, stride:] * bb[:, :-stride]
        right_a = aa[:, stride:] * aa[:, :-stride]
        aa = torch.cat((aa[:, :stride], right_a), 1)
        bb = torch.cat((bb[:, :stride], right_b), 1)
        stride *= 2
    return bb if initial is None else bb + aa * initial[:, None]


class EvidenceMixer(nn.Module):
    def __init__(self, kind, width):
        super().__init__()
        self.kind = kind
        self.project = nn.Linear(width, 3 * width)
        self.out = nn.Linear(width, width, bias=False)
        with torch.no_grad():
            self.project.bias[width:2*width].fill_(2.)
            self.project.bias[2*width:].zero_()

    def coefficients(self, x):
        value, retention, weight = self.project(x).chunk(3, -1)
        a = retention.sigmoid()
        w = F.softplus(weight) + 1e-4
        return a, (1-a) * w, value.tanh()

    def forward(self, x):
        a, w, v = self.coefficients(x)
        numerator = scan(a, w*v)
        if self.kind == 'evidence':
            denominator = scan(a, w, torch.ones_like(w[:, 0]))
            numerator = numerator / denominator.clamp_min(1e-6)
        return self.out(numerator)

    def step(self, x, state=None):
        a, w, v = self.coefficients(x)
        if state is None:
            state = (torch.zeros_like(v), torch.ones_like(v)) if self.kind == 'evidence' else torch.zeros_like(v)
        if self.kind == 'evidence':
            old_n, old_d = state
            n, d = a*old_n+w*v, a*old_d+w
            return self.out(n/d.clamp_min(1e-6)), (n, d)
        n = a*state+w*v
        return self.out(n), n


class EvidenceBlock(nn.Module):
    def __init__(self, kind, width):
        super().__init__()
        self.kind = kind
        self.n1, self.n2 = nn.LayerNorm(width), nn.LayerNorm(width)
        if kind == 'evidence_gru':
            self.rnn = nn.GRU(width, width, batch_first=True)
            self.out = nn.Linear(width, width, bias=False)
        else:
            self.mix = EvidenceMixer(kind, width)
        self.ff = nn.Sequential(nn.Linear(width, 2*width), nn.GELU(), nn.Linear(2*width, width))

    def forward(self, x):
        z = self.n1(x)
        y = self.out(self.rnn(z)[0]) if self.kind == 'evidence_gru' else self.mix(z)
        x = x+y
        return x+self.ff(self.n2(x))

    def step(self, x, state):
        z = self.n1(x)
        if self.kind == 'evidence_gru':
            y, state = self.rnn(z[:, None], state)
            y = self.out(y[:, 0])
        else:
            y, state = self.mix.step(z, state)
        x = x+y
        return x+self.ff(self.n2(x)), state


class EvidenceModel(nn.Module):
    def __init__(self, kind, task, width, layers=2):
        super().__init__()
        assert kind in ('evidence', 'evidence_sum', 'evidence_gru')
        self.config = dict(kind=kind, task=task, width=width, layers=layers)
        self.input = nn.Embedding(256, width) if task == 'language' else nn.Linear(5, width)
        self.blocks = nn.ModuleList([EvidenceBlock(kind, width) for _ in range(layers)])
        self.norm = nn.LayerNorm(width)
        self.output = nn.Linear(width, 256 if task == 'language' else 4, bias=False)
        if task == 'language':
            self.output.weight = self.input.weight
            nn.init.normal_(self.input.weight, std=.02)

    def forward(self, x):
        x = self.input(x)
        for block in self.blocks:
            x = block(x)
        return self.output(self.norm(x))

    def step(self, x, state=None):
        if state is None:
            state = [None] * len(self.blocks)
        x, states = self.input(x), []
        for block, old in zip(self.blocks, state):
            x, new = block.step(x, old)
            states.append(new)
        return self.output(self.norm(x)), states

    def parameters_used(self):
        return sum(p.numel() for p in self.parameters())


def load(task, kind, seed=0):
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    width = (44 if task == 'language' else 28) if kind == 'evidence_gru' else (48 if task == 'language' else 32)
    steps = 1800 if task == 'language' else 1200
    path = root/'checkpoints'/f'{task}_{kind}_w{width}_s{seed}_n{steps}.pt'
    saved = torch.load(path, weights_only=False)
    model = EvidenceModel(**saved['config'])
    model.load_state_dict(saved['model'])
    return model.eval(), path


if __name__ == '__main__':
    import argparse
    import json
    import pathlib
    parser = argparse.ArgumentParser()
    parser.add_argument('--task', choices=['language', 'care'], default='care')
    parser.add_argument('--kind', choices=['evidence', 'evidence_sum', 'evidence_gru'], default='evidence')
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--prompt', default='The ')
    parser.add_argument('--tokens', type=int, default=160)
    args = parser.parse_args()
    torch.set_num_threads(1)
    model, checkpoint = load(args.task, args.kind, args.seed)
    state = None
    with torch.no_grad():
        if args.task == 'language':
            prefix = args.prompt.encode('utf-8')
            if not prefix:
                raise ValueError('The prompt must contain at least one byte')
            for token in prefix:
                logits, state = model.step(torch.tensor([token]), state)
            produced = bytearray(prefix)
            generator = torch.Generator().manual_seed(2026)
            for _ in range(args.tokens):
                token = torch.multinomial((logits[0]/.8).softmax(-1), 1, generator=generator)
                produced.append(token.item())
                logits, state = model.step(token, state)
            print(json.dumps(dict(checkpoint=str(checkpoint), text=produced.decode('utf-8',errors='replace'),
                                  note='Tiny byte model; generated bytes are not evidence of human-care competence.'),indent=2))
        else:
            from accountable_care import choose
            root = pathlib.Path(__file__).resolve().parents[1]
            record = json.loads((root/'results'/f'accountable_selection_{args.kind}_{args.seed}.json').read_text())
            history = [(0, 1), (2, 1), (1, 0), (0, 1), (2, 1), (3, 0)]*3
            for action, positive in history:
                x = torch.zeros(1, 5); x[0, action]=1; x[0, 4]=2*positive-1
                logits, state = model.step(x, state)
            p = logits.sigmoid()
            costs = torch.tensor([[[.4, .1, .2, .3]]])
            permission = torch.tensor([[[True, True, False, True]]])
            threshold = record['selected_threshold']
            action, assist = choose(p[:, None], costs, permission, torch.tensor([threshold]))
            print(json.dumps(dict(checkpoint=str(checkpoint), probabilities=p[0].tolist(),
                                  helper_costs=costs[0,0].tolist(),permission=permission[0,0].tolist(),
                                  calibrated_threshold=threshold,
                                  decision=int(action.item()) if assist.item() else 'abstain',
                                  note='Synthetic example; the calibration certificate assumes the declared simulator distribution.'),indent=2))
