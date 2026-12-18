"""Run-to-run agreement of the GSS single-answer predictions (supplement Appendix D5; article Section 4.2).

The GSS benchmark released two generation runs (seeds 0 and 1), both sampled at temperature 1.0. For each
model, this program reports the share of respondent-question pairs for which the model gave the same single
answer in both runs, and the number of model-question pairs whose usable predictions were identical in both runs.
It also reports how many model-question pairs produced identical out-of-sample precision estimates, using the
released leave-one-out results.

Usage:
    python scripts/run_agreement.py GSS_BUILD results/out_of_sample_llm_alone_results.csv > results/run_agreement.txt
"""
import sys, json, glob
import numpy as np, pandas as pd

B, OOS = sys.argv[1], sys.argv[2]
rows = [json.loads(l) for p in sorted(glob.glob(f'{B}/llm_runs/*.jsonl')) for l in open(p) if l.strip()]
L = pd.DataFrame(rows)
A = L[(L['style'] == 'A') & (L['valid'] == True)].copy()
A['respondent_id'] = A['respondent_id'].astype(str)
A['pred'] = A['pred'].astype(str)
w = A.pivot_table(index=['model_name', 'question_id', 'respondent_id'], columns='seed', values='pred', aggfunc='first').dropna()
w['same'] = w[0] == w[1]

print('GSS single-answer predictions: same answer in both released runs (temperature 1.0)')
for m, s in w.groupby(level='model_name')['same']:
    print(f'  {m:20s} {s.mean():6.1%}  ({int(s.sum())} of {len(s)} respondent-question pairs)')
pairs = w.groupby(level=['model_name', 'question_id'])['same'].all()
print(f'Model-question pairs with identical predictions for every respondent: {int(pairs.sum())} of {len(pairs)}')

o = pd.read_csv(OOS)
o = o[(o['src'] == 'GSS') & (o['style'] == 'A')]
p = o.pivot_table(index=['model', 'q'], columns='seed', values='loo')
same = int((np.abs(p[0] - p[1]) < 1e-9).sum())
print(f'Model-question pairs with identical out-of-sample precision estimates in both runs: {same} of {len(p)}')
