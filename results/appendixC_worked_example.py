"""Appendix C worked example: draws the illustrative sample and computes every printed figure.

Usage: python scripts/appendixC_worked_example.py "$TWIN_DIR" results/appendixC_worked_example.txt
The frame is the 600 Twin-2K-500 participants with both a human answer and a default
digital-twin prediction for the Defaults study outcome target_behavior_green. A simple
random sample of 200 is drawn without replacement with a fixed seed (20261221), chosen
before the draw. All quantities follow Appendix C, Calculations 1 to 6.
"""
import sys, glob, numpy as np, pandas as pd
T, OUT = sys.argv[1], sys.argv[2]
SEED, N_SAMPLE, ITEM = 20261221, 200, 'target_behavior_green'
fn = [f for f in glob.glob(T + '/*/test/*individual level.csv') if 'Defaults' in f][0]
dd = pd.read_csv(fn); g = dd[dd.variable_name == ITEM]
h = g[g.respondent_type == 'human'].set_index('TWIN_ID').value
t = g[g.respondent_type == 'twin'].set_index('TWIN_ID').value
mm = pd.concat([h, t], axis=1, keys=['h', 't'], join='inner').apply(pd.to_numeric, errors='coerce').dropna().sort_index()
lv = sorted(pd.to_numeric(h, errors='coerce').dropna().unique())
Yf = (mm.h == lv[1]).astype(float).values; Ff = (mm.t == lv[1]).astype(float).values
N = len(Yf)
idx = np.random.default_rng(SEED).choice(N, size=N_SAMPLE, replace=False)
Y, F = Yf[idx], Ff[idx]; n = len(Y)
cnt = {'pred yes, answered yes': int(((F == 1) & (Y == 1)).sum()), 'pred yes, answered no': int(((F == 1) & (Y == 0)).sum()),
       'pred no, answered yes': int(((F == 0) & (Y == 1)).sum()), 'pred no, answered no': int(((F == 0) & (Y == 0)).sum())}
ybar, Fs, FN = Y.mean(), F.mean(), Ff.mean()
S = ((F - Fs) ** 2).sum()
k = ((F - Fs) * (Y - ybar)).sum() / S
hh = 1 / n + (F - Fs) ** 2 / S
yreg = ybar + k * (FN - Fs)
e = Y - ybar - k * (F - Fs); es = e / (1 - hh); u = (Y - ybar) * n / (n - 1)
su2, se2 = (u ** 2).sum(), (es ** 2).sum(); ess = n * su2 / se2
sy2 = ((Y - ybar) ** 2).sum() / (n - 1)
moe_h = 1.96 * np.sqrt(sy2 / n); moe_a = moe_h * np.sqrt(n / ess)
c = 1 - n / N; nprime = 1 / (c / ess + 1 / N)
# brute-force leave-one-out check of the shortcut formulas
bf = []
for i in range(n):
    m = np.ones(n, bool); m[i] = False
    kk = np.cov(F[m], Y[m], ddof=1)[0, 1] / F[m].var(ddof=1)
    bf.append(Y[i] - Y[m].mean() - kk * (F[i] - F[m].mean()))
lines = [f'frame N={N}; frame predicted yes={int(Ff.sum())}; sample n={n}; seed={SEED}',
         'counts: ' + '; '.join(f'{a}={b}' for a, b in cnt.items()),
         f'Calc1: ybar={ybar:.4f} ({int(Y.sum())} of {n}); Fs={Fs:.4f} ({int(F.sum())} of {n}); FN={FN:.4f} ({int(Ff.sum())} of {N})',
         f'Calc2: k={k:.4f}; group sizes {int(F.sum())}/{int(n - F.sum())}; max h={hh.max():.4f}; stop={(hh.max() >= 0.1) or k <= 0}',
         f'Calc3: yreg={yreg:.4f}',
         f'Calc4: sum u2={su2:.2f}; sum e*2={se2:.2f}; ESSout={ess:.1f}; brute-force leave-one-out check {"passed" if np.max(np.abs(np.array(bf) - es)) < 1e-10 else "FAILED"}',
         f'Calc5: sy2={sy2:.4f}; MOEhuman={moe_h:.4f}; MOEassisted={moe_a:.4f}; narrower by {100 * (1 - moe_a / moe_h):.1f}%',
         f'FPC: c={c:.4f}; MOEhuman_fpc={moe_h * np.sqrt(c):.4f}; MOEassisted_fpc={moe_a * np.sqrt(c):.4f}; nprime={nprime:.1f}; gain={nprime - n:.1f}']
# bootstrap range for ESSout: resample respondents with replacement (seed 1, 10,000 resamples)
def ess_of(y, f):
    m = len(y); fb = f.mean(); s = ((f - fb) ** 2).sum()
    if s == 0: return np.nan
    kk = ((f - fb) * (y - y.mean())).sum() / s; ee = y - y.mean() - kk * (f - fb); hv = 1 / m + (f - fb) ** 2 / s
    return m * (((y - y.mean()) * m / (m - 1)) ** 2).sum() / ((ee / (1 - hv)) ** 2).sum()
rb = np.random.default_rng(1)
boot = [ess_of(Y[i], F[i]) for i in (rb.integers(0, n, n) for _ in range(10000))]
lo, hi = np.nanpercentile(boot, [2.5, 97.5])
lines.append(f'Bootstrap 95% range for ESSout (10,000 resamples): {lo:.1f} to {hi:.1f}')
open(OUT, 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines))
