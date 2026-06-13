# v4_season_effort_distributions.py — 为"锁季节"和"定努力阈值"提供决策依据
# 输出：季节性图(月度清单量 + 每清单物种数) + 努力分布图(时长/距离/团队)
import pandas as pd, numpy as np, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

WS   = r"C:\Users\25316\Desktop\空间分析\小项目"
SAMP = os.path.join(WS, "data", "interim", "sampling_clean.csv")
EBD  = os.path.join(WS, "data", "interim", "ebird_clean.csv")
OUTD = os.path.join(WS, "outputs", "reports")

samp = pd.read_csv(SAMP, low_memory=False)
print(f"清单总数: {len(samp):,}")

# ── A. 季节性：月度清单量 + 每清单物种数（生物学信号，弱努力依赖）──────────────
cl_per_month = samp.groupby("month")["cl_id"].nunique()

ebd = pd.read_csv(EBD, low_memory=False, usecols=["cl_id", "species", "month"])
sp_per_cl = ebd.groupby("cl_id").agg(n_sp=("species", "nunique"), month=("month", "first"))
mean_sp_month = sp_per_cl.groupby("month")["n_sp"].mean()
total_sp_month = ebd.groupby("month")["species"].nunique()

print("\n[季节性] 月度模式：")
print(f"{'月':>3} {'清单数':>8} {'每清单物种均值':>14} {'当月累计物种':>12}")
for m in range(1, 13):
    print(f"{m:>3} {cl_per_month.get(m,0):>8,} {mean_sp_month.get(m,np.nan):>14.1f} {total_sp_month.get(m,0):>12}")

fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
ax[0].bar(cl_per_month.index, cl_per_month.values, color="#5a8fbf")
ax[0].set_xlabel("Month"); ax[0].set_ylabel("# checklists"); ax[0].set_title("Sampling effort by month")
ax[0].set_xticks(range(1,13))
ax2 = ax[1]
ax2.plot(mean_sp_month.index, mean_sp_month.values, "-o", color="#d6492f", label="Mean species / checklist")
ax2.set_xlabel("Month"); ax2.set_ylabel("Mean species per checklist", color="#d6492f")
ax2.set_xticks(range(1,13)); ax2.set_title("Per-checklist richness by month (effort-light)")
ax2b = ax2.twinx()
ax2b.plot(total_sp_month.index, total_sp_month.values, "--s", color="#2c6fbb", label="Total species (month)")
ax2b.set_ylabel("Total species detected", color="#2c6fbb")
plt.tight_layout(); fig.savefig(os.path.join(OUTD, "seasonality.png"), dpi=150)
print(f"✓ {os.path.join(OUTD, 'seasonality.png')}")

# ── B. 努力分布：时长 / 距离 / 团队规模（定阈值用）────────────────────────────
print("\n[努力分布] 关键分位数与最佳实践越界比例：")
def report(col, label, lo, hi, unit):
    s = pd.to_numeric(samp[col], errors="coerce")
    valid = s.notna()
    q = s.quantile([.05,.25,.5,.75,.90,.95,.99])
    print(f"\n  {label} ({unit})  缺失={(~valid).sum():,} ({(~valid).mean()*100:.0f}%)")
    print(f"    分位 5/25/50/75/90/95/99 = " + " / ".join(f"{q[p]:.1f}" for p in [.05,.25,.5,.75,.90,.95,.99]))
    if lo is not None:
        print(f"    < {lo}{unit}: {(s<lo).sum():,} ({(s<lo).mean()*100:.1f}%)")
    if hi is not None:
        print(f"    > {hi}{unit}: {(s>hi).sum():,} ({(s>hi).mean()*100:.1f}%)")
    return s

dur = report("duration_min", "时长", 5, 300, "min")
dist = report("effort_km", "距离", None, 5, "km")
obs = report("n_observers", "观测者数", None, 10, "人")

fig2, ax = plt.subplots(1, 3, figsize=(15, 4))
ax[0].hist(dur.dropna().clip(upper=600), bins=60, color="#5a8fbf"); ax[0].axvline(5,color="r",ls="--"); ax[0].axvline(300,color="r",ls="--")
ax[0].set_title("Duration (min, clip 600)"); ax[0].set_xlabel("min")
ax[1].hist(dist.dropna().clip(upper=20), bins=60, color="#5a8fbf"); ax[1].axvline(5,color="r",ls="--")
ax[1].set_title("Distance (km, clip 20)"); ax[1].set_xlabel("km")
ax[2].hist(obs.dropna().clip(upper=30), bins=30, color="#5a8fbf"); ax[2].axvline(10,color="r",ls="--")
ax[2].set_title("# observers (clip 30)"); ax[2].set_xlabel("observers")
plt.tight_layout(); fig2.savefig(os.path.join(OUTD, "effort_distributions.png"), dpi=150)
print(f"\n✓ {os.path.join(OUTD, 'effort_distributions.png')}")

# 最佳实践联合过滤会保留多少
s_dur = pd.to_numeric(samp["duration_min"], errors="coerce")
s_dist = pd.to_numeric(samp["effort_km"], errors="coerce")
s_obs = pd.to_numeric(samp["n_observers"], errors="coerce")
keep = (s_dur.between(5,300)) & (s_dist.fillna(0)<=5) & (s_obs.fillna(1)<=10)
print(f"\n[联合过滤预估] 时长5–300 & 距离≤5km & 团队≤10 → 保留 {keep.sum():,}/{len(samp):,} ({keep.mean()*100:.0f}%)")
print(f"  (注: 距离/团队缺失按 stationary/单人 处理)")
