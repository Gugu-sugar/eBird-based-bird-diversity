# diag_ols_residuals.py — 回应指导老师点1/点5b
# 从 grid_stats 直接拟合 线性 vs 二次 两个 OLS，画 residual-vs-fitted 与 QQ
# 看线性模型残差是否有 U 形/弧度，以及二次项是否消除它
import pandas as pd, numpy as np, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats as ss

WS = r"C:\Users\25316\Desktop\空间分析\小项目"
df = pd.read_csv(os.path.join(WS, "data", "interim", "grid_stats.csv"))
d = df[(df["cl_count"] >= 5) & df["H_shannon"].notna()].copy()
d["log_cl"] = np.log(d["cl_count"] + 1)
y = d["H_shannon"].values
x = d["log_cl"].values
xc = x - x.mean()

def ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    fit = X @ beta
    return fit, y - fit, beta

# 线性： H ~ log_cl
X1 = np.column_stack([np.ones_like(x), x])
fit1, res1, b1 = ols(X1, y)
# 二次： H ~ log_cl_c + log_cl_c^2
X2 = np.column_stack([np.ones_like(xc), xc, xc**2])
fit2, res2, b2 = ols(X2, y)

def lowess_like(xx, yy, nb=12):
    # 分箱均值，描出残差趋势
    qs = np.linspace(xx.min(), xx.max(), nb+1)
    cx, cy = [], []
    for i in range(nb):
        m = (xx >= qs[i]) & (xx <= qs[i+1])
        if m.sum() > 2:
            cx.append(xx[m].mean()); cy.append(yy[m].mean())
    return np.array(cx), np.array(cy)

fig, ax = plt.subplots(2, 2, figsize=(12, 9))
for col, (fit, res, title) in enumerate([
        (fit1, res1, "Linear: H ~ log(cl)"),
        (fit2, res2, "Quadratic: H ~ log(cl) + log(cl)^2")]):
    a = ax[0, col]
    a.scatter(fit, res, s=10, alpha=0.4, color="#2c6fbb")
    a.axhline(0, color="k", lw=1)
    bx, by = lowess_like(fit, res)
    a.plot(bx, by, "-o", color="#d6492f", lw=2, ms=4, label="binned mean (trend)")
    a.set_xlabel("Fitted H"); a.set_ylabel("Residual"); a.set_title(f"{title}\nResidual vs Fitted")
    a.legend(); a.grid(alpha=0.3)
    # QQ
    a2 = ax[1, col]
    ss.probplot(res, dist="norm", plot=a2)
    a2.set_title(f"{title}\nNormal QQ of residuals")
    a2.grid(alpha=0.3)

plt.tight_layout()
out = os.path.join(WS, "outputs", "reports", "ols_residual_diagnostics.png")
fig.savefig(out, dpi=150)

# 数值总结
def adjr2(y, res, k):
    ss_res = np.sum(res**2); ss_tot = np.sum((y - y.mean())**2)
    n = len(y); r2 = 1 - ss_res/ss_tot
    return 1 - (1-r2)*(n-1)/(n-k-1)

print(f"线性  Adj R² = {adjr2(y,res1,1):.3f}   残差偏度={ss.skew(res1):+.2f}  峰度={ss.kurtosis(res1):+.2f}  JB p={ss.jarque_bera(res1)[1]:.2e}")
print(f"二次  Adj R² = {adjr2(y,res2,2):.3f}   残差偏度={ss.skew(res2):+.2f}  峰度={ss.kurtosis(res2):+.2f}  JB p={ss.jarque_bera(res2)[1]:.2e}")
print(f"二次项系数 = {b2[2]:+.3f}（<0 即饱和）")
# 残差弧度量化：fitted 最高20% vs 最低20% 的残差均值
def arc(fit, res):
    hi = fit >= np.percentile(fit, 80); lo = fit <= np.percentile(fit, 20)
    return res[lo].mean(), res[hi].mean()
print(f"线性  低fitted残差均值={arc(fit1,res1)[0]:+.2f}  高fitted残差均值={arc(fit1,res1)[1]:+.2f}  ← U形信号")
print(f"二次  低fitted残差均值={arc(fit2,res2)[0]:+.2f}  高fitted残差均值={arc(fit2,res2)[1]:+.2f}")
print(f"✓ 图: {out}")
