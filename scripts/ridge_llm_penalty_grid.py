"""Penalty-grid check: does adding the LLM prediction to the same-facts ridge regression help at every penalty?

Supplement Appendix D7 and article Section 4.2 report the change in the median precision equivalent when the
LLM prediction is added to the seven-fact ridge regression. The original programs report that change at a
penalty of 10. This program repeats the same calculation at each penalty in the fixed grid (1, 10, 50, 200),
in both independently written implementations. The data handling, predictor coding, ridge fit, leave-one-out
evaluation, and precision-equivalent formula are copied unchanged from:

  Implementation A: scripts/covariate_benchmark.py
  Implementation B: scripts/covariate_independent_check.py

Only the penalty changes. At a penalty of 10 the output reproduces the medians in those programs' frozen outputs.

Usage:
    python scripts/ridge_llm_penalty_grid.py GSS_BUILD results/ridge_llm_penalty_grid.csv
"""
import sys, json, glob
import numpy as np, pandas as pd

B = sys.argv[1]; OUT = sys.argv[2]
PENALTIES = [1, 10, 50, 200]
YES = {'abany': [1], 'cappun': [1], 'grass': [1], 'gunlaw': [1], 'happy': [1], 'trust': [1],
       'helpful': [1], 'fair': [2], 'fefam': [1, 2], 'confinan': [1]}

# ---------------------------------------------------------------------------
# Implementation A (copied from scripts/covariate_benchmark.py)
# ---------------------------------------------------------------------------
S = pd.read_parquet(f'{B}/pilot_sample.parquet')
S['y'] = [int(a in YES[q]) for a, q in zip(S.answer_code, S.question_id)]
L = pd.DataFrame([json.loads(l) for p in glob.glob(f'{B}/llm_runs/*.jsonl') for l in open(p) if l.strip()])
L['respondent_id'] = L['respondent_id'].astype(str)
L = L[L['valid'] == True].copy()
def fpred(r):
    q = r['question_id']
    if r['style'] == 'A':
        return float(int(r['pred']) in YES[q])
    d = r['dist']; tot = sum(float(v) for v in d.values())
    return sum(float(d.get(str(c), 0.0)) for c in YES[q]) / tot
L['f'] = L.apply(fpred, axis=1)
S['respondent_id'] = S['respondent_id'].astype(str)
cov = ['age', 'sex', 'race', 'degree', 'region', 'polviews', 'partyid']
L = L.merge(S[['respondent_id', 'question_id', 'y'] + cov], on=['respondent_id', 'question_id'], validate='m:1')

def facts(d):
    # compact coding: age (scaled), female, race dummies, degree/polviews/partyid as ordinal scores, region dummies
    cols = [(d.age.values - 48) / 17.0, (d.sex.values == 2).astype(float)]
    for lv in [2, 3]: cols.append((d.race.values == lv).astype(float))
    cols += [d.degree.values.astype(float), d.polviews.values.astype(float), np.where(d.partyid.values <= 6, d.partyid.values, 3).astype(float)]
    for lv in range(2, 10): cols.append((d.region.values == lv).astype(float))
    X = np.column_stack(cols)
    return X

def loo_r2(y, X, lam):
    n = len(y)
    if np.var(y) == 0: return 0.0
    Xc = np.column_stack([np.ones(n), X])
    P = lam * np.eye(Xc.shape[1]); P[0, 0] = 0
    pred = np.empty(n)
    for i in range(n):
        m = np.ones(n, bool); m[i] = False
        Xt, yt = Xc[m], y[m]
        mu, sd = Xt[:, 1:].mean(0), Xt[:, 1:].std(0); sd[sd == 0] = 1
        Zt = np.column_stack([np.ones(n - 1), (Xt[:, 1:] - mu) / sd])
        b = np.linalg.solve(Zt.T @ Zt + P, Zt.T @ yt)
        pred[i] = np.r_[1, (Xc[i, 1:] - mu) / sd] @ b
    e0 = np.array([y[i] - (y.sum() - y[i]) / (n - 1) for i in range(n)])  # baseline: leave-one-out human mean, as in the paper's out-of-sample analysis
    return 1 - np.sum((y - pred) ** 2) / np.sum(e0 ** 2)

# ---------------------------------------------------------------------------
# Implementation B (copied from scripts/covariate_independent_check.py)
# ---------------------------------------------------------------------------
h = pd.read_parquet(B + '/pilot_sample.parquet')
h['y'] = [int(a in YES[q]) for q, a in zip(h.question_id, h.answer_code)]

def z(v): v = np.asarray(v, float); s = v.std(); return (v - v.mean()) / s if s > 0 else v * 0
def dummies(v, drop_first=True):
    cats = sorted(set(v)); cats = cats[1:] if drop_first else cats
    return [np.asarray([int(x == c) for x in v], float) for c in cats]
def X_seven(d):
    cols = [z(d.age), z(np.asarray(d.age, float) ** 2), z(d.sex == 2)]
    cols += dummies(list(d.race)) + [z(d.degree), z(d.polviews), z(d.partyid)] + dummies(list(d.region))
    return np.column_stack(cols)

def loo_eq(y, X, lam, n_nom=300):
    """Ridge with unpenalized intercept; exact leave-one-out by refitting; baseline = leave-one-out mean."""
    y = np.asarray(y, float); n = len(y); pred = np.empty(n)
    for i in range(n):
        m = np.ones(n, bool); m[i] = False
        Xt, yt = X[m], y[m]; mu = Xt.mean(0); ym = yt.mean()
        A = (Xt - mu); beta = np.linalg.solve(A.T @ A + lam * np.eye(X.shape[1]), A.T @ (yt - ym))
        pred[i] = ym + (X[i] - mu) @ beta
    loo_mean = (y.sum() - y) / (n - 1)
    r2 = 1 - ((y - pred) ** 2).sum() / ((y - loo_mean) ** 2).sum()
    return n_nom / (1 - r2)

recs = []
for fn in glob.glob(B + '/llm_runs/*.jsonl'):
    for l in open(fn):
        d = json.loads(l)
        if str(d['valid']) != 'True': continue
        q = d['question_id']
        if d['style'] == 'A': p = float(int(str(d['pred'])) in YES[q])
        else: p = sum(v for k, v in d['dist'].items() if int(k) in YES[q])
        recs.append((d['model_name'], d['style'], str(d['seed']), d['respondent_id'], q, p))
LB = pd.DataFrame(recs, columns=['model', 'style', 'seed', 'respondent_id', 'question_id', 'f'])

# ---------------------------------------------------------------------------
# The grid. Prediction sets match the article: single answers (80 results) and
# stated probabilities without Llama 3.1 8B (60 results).
# ---------------------------------------------------------------------------
def summarize(R, impl, lam, out):
    for label, sub in [('single answers', R[R['style'] == 'A']),
                       ('stated probabilities, Llama 3.1 8B excluded', R[(R['style'] == 'C') & (R.model != 'llama3.1-8b')])]:
        a, b = sub['regression'].median(), sub['both'].median()
        out.append(dict(implementation=impl, penalty=lam, prediction_set=label, n_results=len(sub),
                        median_regression_alone=a, median_regression_plus_llm=b, change_equivalent_respondents=b - a))

out = []
for lam in PENALTIES:
    rows = []
    for (mo, st, sd, q), g in L.groupby(['model_name', 'style', 'seed', 'question_id']):
        y = g.y.values.astype(float); f = g.f.values.reshape(-1, 1); X = facts(g)
        rows.append(dict(model=mo, style=st, regression=300 / (1 - loo_r2(y, X, float(lam))),
                         both=300 / (1 - loo_r2(y, np.column_stack([X, f]), float(lam)))))
    summarize(pd.DataFrame(rows), 'A', lam, out)

    rows = []
    for (m, s, sd, q), g in LB.groupby(['model', 'style', 'seed', 'question_id']):
        d = h[h.question_id == q].merge(g[['respondent_id', 'f']], on='respondent_id')
        fz = z(d.f).reshape(-1, 1)
        rows.append(dict(model=m, style=s, regression=loo_eq(d.y.values, X_seven(d), lam),
                         both=loo_eq(d.y.values, np.column_stack([X_seven(d), fz]), lam)))
    summarize(pd.DataFrame(rows), 'B', lam, out)

O = pd.DataFrame(out)
O.to_csv(OUT, index=False)
print(O.round(1).to_string(index=False))
c = O.change_equivalent_respondents
print(f'\nChange from adding the LLM, all penalties and both implementations: {c.min():+.1f} to {c.max():+.1f} equivalent respondents')
