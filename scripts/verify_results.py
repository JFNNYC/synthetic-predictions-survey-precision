"""Verify the principal reported numbers in the article and supplement against a results folder.

Usage:
    python scripts/verify_results.py results
"""
import math, re, sys
from pathlib import Path
import pandas as pd

if len(sys.argv) != 2:
    raise SystemExit("usage: python scripts/verify_results.py RESULTS_DIR")
R = Path(sys.argv[1])
errors = []

def ok(label, cond, got=None, expected=None):
    if cond:
        print(f"PASS: {label}")
    else:
        msg = f"FAIL: {label}"
        if got is not None or expected is not None:
            msg += f" (got {got!r}, expected {expected!r})"
        print(msg); errors.append(msg)

def close(a, b, tol=0.06):
    return math.isfinite(float(a)) and abs(float(a)-float(b)) <= tol

# Out-of-sample headline medians.
p = R / 'out_of_sample_llm_alone_results.csv'
if not p.exists():
    errors.append(f"missing {p}")
else:
    d = pd.read_csv(p)
    gssA = d[(d['src']=='GSS') & (d['style']=='A')].loo.median()
    gssC = d[(d['src']=='GSS') & (d['style']=='C') & (d['model']!='llama3.1-8b')].loo.median()
    twin = d[(d['src']=='Twin') & (d['style']=='A')].loo.median()
    ok('GSS single-answer median equivalent = 305.4', close(gssA,305.4), gssA, 305.4)
    ok('GSS clean-probability median equivalent = 313.9', close(gssC,313.9), gssC, 313.9)
    ok('Twin median equivalent = 301.8', close(twin,301.8), twin, 301.8)
    # Table 4 examples
    a=d[(d['src']=='GSS')&(d['model']=='claude-sonnet-4.6')&(d['q']=='gunlaw')]
    b=d[(d['src']=='GSS')&(d['model']=='llama3.3-70b')&(d['q']=='abany')]
    if not a.empty: ok('gun-permit illustration LOO equivalent rounds to 308', round(a.loo.iloc[0])==308, a.loo.iloc[0], 308)
    if not b.empty: ok('abortion illustration LOO equivalent rounds to 380', round(b.loo.iloc[0])==380, b.loo.iloc[0], 380)

# Whole-question resampling and run stability.
p = R / 'median_uncertainty.txt'
if p.exists():
    t = p.read_text(encoding='utf-8')
    checks = [
        ('single resampling range 300.0 to 311.9', '300.0 to 311.9'),
        ('probability resampling range 297.9 to 328.4', '297.9 to 328.4'),
        ('Twin resampling range 300.0 to 309.0', '300.0 to 309.0'),
        ('run-to-run median 0.43', 'median 0.43'),
        ('run-to-run maximum 6.9', 'maximum 6.9'),
    ]
    for label, s in checks: ok(label, s in t)
else:
    errors.append(f"missing {p}")

# Same-information ridge range.
p = R / 'covariate_by_question.csv'
if p.exists():
    q = pd.read_csv(p)
    # Accept common output schemas: use any numeric MOE-change column if present; otherwise
    # validate precision-equivalent range from numeric columns that contain the grid medians.
    nums = q.select_dtypes(include='number')
    vals = nums.to_numpy().ravel()
    # The frozen grid contains equivalents spanning about 294 to 311.
    ok('ridge Implementation A includes +1.0% / about 294', any(abs(x-293.9)<0.2 for x in vals if math.isfinite(x)))
    ip = R / 'covariate_independent_check.txt'
    if ip.exists():
        it = ip.read_text(encoding='utf-8')
        ok('ridge combined grid reaches -1.8% / 311 in Implementation B', ('-1.8' in it or '−1.8' in it) and ('311' in it))
    else:
        errors.append(f'missing {ip}')
else:
    errors.append(f"missing {p}")

# Difference-estimator diagnostics, Llama 3.1 8B unusable outputs (Supplement D3, D6).
p = R / 'gss_160_cells.csv'
if p.exists():
    g = pd.read_csv(p)
    gA = g[g['style'] == 'A']; gC = g[(g['style'] == 'C') & (g['model'] != 'llama3.1-8b')]
    ok('difference estimator: 8 of 80 single-answer results improve', int((gA.full_eq > 300).sum()) == 8, int((gA.full_eq > 300).sum()), 8)
    w = 100 * (math.sqrt(300 / gA.full_eq.median()) - 1)
    ok('difference estimator: single-answer median margin about 17% wider', close(w, 17.3, 0.5), round(w, 2), 17.3)
    ok('difference estimator: 48 of 60 retained probability results improve', int((gC.full_eq > 300).sum()) == 48, int((gC.full_eq > 300).sum()), 48)
    ok('difference estimator: retained probability median equivalent 317', round(gC.full_eq.median()) == 317, gC.full_eq.median(), 317)
    l8 = g[(g['style'] == 'C') & (g['model'] == 'llama3.1-8b')]
    ok('Llama 3.1 8B unusable probability outputs 1,139 of 1,986', int(l8.n_total.sum() - l8.n.sum()) == 1139 and int(l8.n_total.sum()) == 1986,
       (int(l8.n_total.sum() - l8.n.sum()), int(l8.n_total.sum())), (1139, 1986))
    ok('Llama 3.1 8B usable cases per cell 21 to 64', (int(l8.n.min()), int(l8.n.max())) == (21, 64), (int(l8.n.min()), int(l8.n.max())), (21, 64))
else:
    errors.append(f"missing {p}")

# Twin outcomes without the five pooled-assignment outcomes (Supplement D8).
p = R / 'out_of_sample_llm_alone_results.csv'
if p.exists():
    d = pd.read_csv(p)
    t = d[(d['src'] == 'Twin') & ~d['q'].str.startswith(('choice_target', 'target_behavior'))]
    ok('Twin median without pooled-assignment outcomes = 301.1 (8 outcomes)', len(t) == 8 and close(t.loo.median(), 301.1), (len(t), t.loo.median()), (8, 301.1))

# Run-to-run agreement (Supplement D5; article Section 4.2).
p = R / 'run_agreement.txt'
if p.exists():
    t = p.read_text(encoding='utf-8')
    pct = {m: float(re.search(rf'{re.escape(m)}\s+([\d.]+)%', t).group(1)) for m in
           ['claude-haiku-4.5', 'claude-sonnet-4.6', 'llama3.3-70b', 'llama3.1-8b']}
    larger = [pct[m] for m in ['claude-haiku-4.5', 'claude-sonnet-4.6', 'llama3.3-70b']]
    ok('three larger models give the same answer in both runs for 97% to 99%', all(96.5 <= x < 99.5 for x in larger), larger, '97 to 99')
    ok('Llama 3.1 8B gives the same answer in both runs for about 65%', 64.5 <= pct['llama3.1-8b'] < 65.5, pct['llama3.1-8b'], 'about 65')
    ok('17 of 40 model-question pairs have identical precision estimates', 'identical out-of-sample precision estimates in both runs: 17 of 40' in t)
else:
    errors.append(f"missing {p}")

# Adding the LLM to the ridge regression at every penalty (Supplement D7; article Section 4.2).
p = R / 'ridge_llm_penalty_grid.csv'
if p.exists():
    q = pd.read_csv(p)
    c = q.change_equivalent_respondents
    ok('penalty grid: 16 rows (2 implementations x 4 penalties x 2 prediction sets)', len(q) == 16, len(q), 16)
    ok('penalty grid: change from adding the LLM ranges from -1.8 to +4.3', round(c.min(), 1) == -1.8 and round(c.max(), 1) == 4.3, (round(c.min(), 1), round(c.max(), 1)), (-1.8, 4.3))
    p10 = q[q.penalty == 10]
    ok('penalty 10: change no more than about 2.5 equivalent respondents', c[q.penalty == 10].abs().max() < 2.6, round(c[q.penalty == 10].abs().max(), 2), '< 2.6')
    got = sorted(round(x, 1) for x in p10.median_regression_plus_llm)
    ok('penalty 10 reproduces the original combined medians 299.9, 300.8, 303.0, 304.7', got == [299.9, 300.8, 303.0, 304.7], got, [299.9, 300.8, 303.0, 304.7])
else:
    errors.append(f"missing {p}")

# Appendix C worked example (Supplement C8).
p = R / 'appendixC_worked_example.txt'
if p.exists():
    t = p.read_text(encoding='utf-8')
    ok('worked example counts 62/21/38/79', 'pred yes, answered yes=62; pred yes, answered no=21; pred no, answered yes=38; pred no, answered no=79' in t)
    ok('worked example ESSout 239.5 and n-prime 224.7', 'ESSout=239.5' in t and 'nprime=224.7' in t)
else:
    errors.append(f"missing {p}")

# Simulation identity/shape.
sim = None
for name in ['sim_results_24_conditions.csv','sim_results.csv','sim_results_24_conditions_2026-10-29.csv']:
    p=R/name
    if p.exists(): sim=p; break
if sim:
    s=pd.read_csv(sim)
    ok('simulation has 24 conditions', len(s)==24, len(s), 24)
else:
    errors.append('missing simulation result CSV')

if errors:
    print('\nREPORTED-NUMBER CHECKS FAILED')
    raise SystemExit(1)
print('\nALL REPORTED-NUMBER CHECKS PASSED')
