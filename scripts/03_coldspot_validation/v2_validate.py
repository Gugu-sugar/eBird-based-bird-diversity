# v2_validate.py — 冷点独立验证：#2 稀疏化（等样本量） + #3 优势度/组成
# 输入：checklist_species_target.csv
# 输出：rarefaction_curve.csv, percell_equal_n.csv, top_species.csv,
#       summary_stats.csv, figures/rarefaction.png
import pandas as pd
import numpy as np
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

rng = np.random.default_rng(42)
WS  = r"C:\Users\25316\Desktop\空间分析\小项目"
DIR = os.path.join(WS, "outputs", "coldspot_validation")
FIGDIR = os.path.join(DIR, "figures"); os.makedirs(FIGDIR, exist_ok=True)
df = pd.read_csv(os.path.join(DIR, "checklist_species_target.csv"))
tgt = pd.read_csv(os.path.join(DIR, "target_cells.csv"))

GROUPS = {"coldspot_shanghai": "上海冷点", "hotspot_bohai": "渤海热点"}

# ── 构建：每组 cl_id -> 物种索引数组 ─────────────────────────────────────────
def build(sub):
    sp_codes, uniq = pd.factorize(sub["species"])
    sub = sub.assign(sp=sp_codes)
    cl_groups = sub.groupby("cl_id")["sp"].apply(lambda s: np.array(s.unique()))
    return list(cl_groups.values), len(uniq)   # list of arrays, n_species

def H_from_freq(freq, n):
    pi = freq[freq > 0] / n
    return float(-np.sum(pi * np.log(pi)))

def rarefy_once(cl_arrays, n_sp, n, rng):
    idx = rng.choice(len(cl_arrays), size=n, replace=False)
    freq = np.zeros(n_sp)
    for i in idx:
        freq[cl_arrays[i]] += 1
    H = H_from_freq(freq, n)
    S = int((freq > 0).sum())
    return H, S

group_data = {}
for g in GROUPS:
    arrs, n_sp = build(df[df["group"] == g])
    group_data[g] = (arrs, n_sp)
    print(f"{GROUPS[g]}: 清单 {len(arrs)}, 物种 {n_sp}")

# ── #2a 稀疏化曲线（等样本量下 H 与 S） ──────────────────────────────────────
B = 200
ladder = [5, 10, 20, 50, 100, 200, 300, 500, 800, 1100, 1500]
rows = []
for g in GROUPS:
    arrs, n_sp = group_data[g]
    maxn = len(arrs)
    for n in ladder:
        if n > maxn:
            continue
        Hs, Ss = [], []
        for _ in range(B):
            H, S = rarefy_once(arrs, n_sp, n, rng)
            Hs.append(H); Ss.append(S)
        rows.append({
            "group": g, "n_checklists": n,
            "H_mean": np.mean(Hs), "H_lo": np.percentile(Hs, 2.5), "H_hi": np.percentile(Hs, 97.5),
            "S_mean": np.mean(Ss), "S_lo": np.percentile(Ss, 2.5), "S_hi": np.percentile(Ss, 97.5),
        })
raref = pd.DataFrame(rows)
raref.to_csv(os.path.join(DIR, "rarefaction_curve.csv"), index=False, encoding="utf-8-sig")

# ── #2b 等样本量直接对比（关键检验：n=100，两组都支持） ──────────────────────
print("\n[等样本量对比] 在相同清单数下，两组 H：")
for n in [50, 100, 500, 1500]:
    sub = raref[raref["n_checklists"] == n]
    if set(sub["group"]) == set(GROUPS):
        c = sub[sub.group == "coldspot_shanghai"].iloc[0]
        h = sub[sub.group == "hotspot_bohai"].iloc[0]
        print(f"  n={n:>4}: 上海冷点 H={c.H_mean:5.2f} [{c.H_lo:.1f},{c.H_hi:.1f}]  | "
              f"渤海热点 H={h.H_mean:5.2f} [{h.H_lo:.1f},{h.H_hi:.1f}]  | "
              f"差距 {h.H_mean-c.H_mean:+.2f}  S: {c.S_mean:.0f} vs {h.S_mean:.0f}")

# ── #2c 逐格等样本量（控制空间范围）：每格抽 n0=13，比较 cold vs hot 格 ───────
n0 = 13
print(f"\n[逐格控制范围] 每格随机抽 {n0} 份清单算 H（重复 {B} 次取均值），比较冷/热格分布：")
percell = []
for fid in tgt["FID_GRID"]:
    sub = df[df["FID_GRID"] == fid]
    arrs, n_sp = build(sub)
    if len(arrs) < n0:
        continue
    Hs = [rarefy_once(arrs, n_sp, n0, rng)[0] for _ in range(B)]
    grp = tgt[tgt.FID_GRID == fid]["group"].iloc[0]
    percell.append({"FID_GRID": fid, "group": grp, "n_pool": len(arrs), "H_rarefied": np.mean(Hs)})
pc = pd.DataFrame(percell)
pc.to_csv(os.path.join(DIR, "percell_equal_n.csv"), index=False, encoding="utf-8-sig")
cold_H = pc[pc.group == "coldspot_shanghai"]["H_rarefied"].values
hot_H  = pc[pc.group == "hotspot_bohai"]["H_rarefied"].values
print(f"  上海冷点格 (n={len(cold_H)}): H_rarefied 均值={cold_H.mean():.2f}  范围=[{cold_H.min():.1f},{cold_H.max():.1f}]")
print(f"  渤海热点格 (n={len(hot_H)}): H_rarefied 均值={hot_H.mean():.2f}  范围=[{hot_H.min():.1f},{hot_H.max():.1f}]")
# Mann-Whitney U（无 scipy 则用秩和近似）
try:
    from scipy.stats import mannwhitneyu
    U, p = mannwhitneyu(cold_H, hot_H, alternative="less")
    print(f"  Mann-Whitney U(冷<热) p={p:.4f}  → {'冷点格显著更低' if p<0.05 else '不显著'}")
except Exception as e:
    print(f"  (scipy 不可用: {e})")

# ── #3 优势度 / 组成 ─────────────────────────────────────────────────────────
print("\n[#3 优势度与组成]")
summary = []
top_tables = {}
for g in GROUPS:
    sub = df[df["group"] == g]
    n_cl = sub["cl_id"].nunique()
    freq = sub.groupby("species")["cl_id"].nunique()          # 检出该种的清单数
    pi = freq / n_cl                                           # 检出率（可达1）
    ri = freq / freq.sum()                                     # 归一相对频度
    S = int((freq > 0).sum())
    H = float(-np.sum(pi * np.log(pi)))
    J = H / np.log(S)
    berger = float(pi.max())                                  # 最普遍种的检出率
    simpson_D = float(np.sum(ri**2))                           # 归一优势度
    core50 = int((pi >= 0.5).sum())                            # 半数以上清单都有的“核心普遍种”
    # Chao2 渐近真实物种数（incidence-based）
    Q1 = int((freq == 1).sum()); Q2 = int((freq == 2).sum())
    chao2 = S + (n_cl-1)/n_cl * (Q1**2)/(2*Q2) if Q2 > 0 else S + (n_cl-1)/n_cl*Q1*(Q1-1)/2
    summary.append({"group": g, "n_checklists": n_cl, "S_observed": S, "chao2": round(chao2,1),
                    "H_shannon": round(H,2), "J_evenness": round(J,3),
                    "BergerParker_detrate": round(berger,3), "Simpson_D": round(simpson_D,4),
                    "core_species_pi>=0.5": core50})
    top = pi.sort_values(ascending=False).head(15)
    top_tables[g] = pd.DataFrame({"species": top.index, "detect_rate": top.values.round(3)})
    print(f"\n  ── {GROUPS[g]} ──  清单 {n_cl}, S={S}, Chao2={chao2:.0f}, H={H:.2f}, J={J:.3f}, "
          f"最普遍种检出率={berger:.2f}, 核心普遍种(pi≥0.5)={core50}")
    for sp, p in top.head(10).items():
        print(f"      {p:.2f}  {sp}")

pd.DataFrame(summary).to_csv(os.path.join(DIR, "summary_stats.csv"), index=False, encoding="utf-8-sig")
# 并排 top 物种表
tt = pd.concat([top_tables["coldspot_shanghai"].add_suffix("_cold"),
                top_tables["hotspot_bohai"].add_suffix("_hot")], axis=1)
tt.to_csv(os.path.join(DIR, "top_species.csv"), index=False, encoding="utf-8-sig")

# ── 出图：稀疏化曲线 ─────────────────────────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(12, 5))
colors = {"coldspot_shanghai": "#2c6fbb", "hotspot_bohai": "#d6492f"}
labels = {"coldspot_shanghai": "Shanghai cold spot", "hotspot_bohai": "Bohai hot spot"}
for metric, ax, ylab in [("H", axes[0], "Shannon H (rarefied)"), ("S", axes[1], "Species richness (rarefied)")]:
    for g in GROUPS:
        s = raref[raref.group == g].sort_values("n_checklists")
        ax.plot(s["n_checklists"], s[f"{metric}_mean"], "-o", color=colors[g], label=labels[g], ms=4)
        ax.fill_between(s["n_checklists"], s[f"{metric}_lo"], s[f"{metric}_hi"], color=colors[g], alpha=0.2)
    ax.set_xlabel("Number of checklists (rarefied)"); ax.set_ylabel(ylab)
    ax.set_xscale("log"); ax.legend(); ax.grid(alpha=0.3)
axes[0].set_title("Equal-effort diversity: H")
axes[1].set_title("Equal-effort richness: S")
plt.tight_layout()
fig.savefig(os.path.join(FIGDIR, "rarefaction.png"), dpi=150)
print(f"\n✓ 图已保存: {os.path.join(FIGDIR, 'rarefaction.png')}")
print(f"✓ 全部结果 → {DIR}")
