# v3_hill_index_robustness.py — 回应"是不是香农熵导致上海低"
# 在等样本量下计算 Hill 数 q=0(丰富度)/q=1(香农)/q=2(辛普森) incidence-based
# q 越大越看重优势/均匀度。若 q=0 上海就已显著低 → 不是香农的锅
import pandas as pd, numpy as np, os
rng = np.random.default_rng(7)
WS  = r"C:\Users\25316\Desktop\空间分析\小项目"
DIR = os.path.join(WS, "outputs", "coldspot_validation")
df  = pd.read_csv(os.path.join(DIR, "checklist_species_target.csv"))
GROUPS = {"coldspot_shanghai": "上海冷点", "hotspot_bohai": "渤海热点"}

def build(sub):
    codes, uniq = pd.factorize(sub["species"])
    sub = sub.assign(sp=codes)
    g = sub.groupby("cl_id")["sp"].apply(lambda s: np.array(s.unique()))
    return list(g.values), len(uniq)

def hill_incidence(cl_arrays, n_sp, n, rng):
    """抽 n 份清单，按 incidence 频度算 Hill q0/q1/q2"""
    idx = rng.choice(len(cl_arrays), size=n, replace=False)
    m = np.zeros(n_sp)
    for i in idx:
        m[idx_arr := cl_arrays[i]] += 1     # incidence count per species
    m = m[m > 0]
    U = m.sum()
    p = m / U
    q0 = len(m)
    q1 = float(np.exp(-np.sum(p * np.log(p))))     # exp(Shannon)
    q2 = float(1.0 / np.sum(p**2))                  # inverse Simpson
    # 同时给出我们正在用的“检测率 H”（pi=m/n，不归一）
    pi = m / n
    H_det = float(-np.sum(pi * np.log(pi)))
    return q0, q1, q2, H_det

data = {g: build(df[df.group == g]) for g in GROUPS}
for g in GROUPS:
    print(f"{GROUPS[g]}: 清单 {len(data[g][0])}, 物种 {data[g][1]}")

B = 300
print(f"\n等样本量 Hill 数谱系（{B} 次自助，均值[95%CI]）：")
print(f"{'n':>5} {'指数':<14} {'上海冷点':>20} {'渤海热点':>20} {'冷/热比':>8}")
for n in [50, 100, 500]:
    res = {g: {k: [] for k in ["q0","q1","q2","Hdet"]} for g in GROUPS}
    for g in GROUPS:
        arrs, n_sp = data[g]
        if n > len(arrs):
            continue
        for _ in range(B):
            q0,q1,q2,hd = hill_incidence(arrs, n_sp, n, rng)
            res[g]["q0"].append(q0); res[g]["q1"].append(q1)
            res[g]["q2"].append(q2); res[g]["Hdet"].append(hd)
    if not res["coldspot_shanghai"]["q0"] or not res["hotspot_bohai"]["q0"]:
        continue
    names = {"q0":"q0 丰富度(均匀度盲)","q1":"q1 香农(exp H)","q2":"q2 辛普森(逆)","Hdet":"检测率H(现用)"}
    for k in ["q0","q1","q2","Hdet"]:
        c = np.array(res["coldspot_shanghai"][k]); h = np.array(res["hotspot_bohai"][k])
        ratio = c.mean()/h.mean()
        print(f"{n:>5} {names[k]:<14} {c.mean():7.1f}[{np.percentile(c,2.5):.0f},{np.percentile(c,97.5):.0f}]"
              f"   {h.mean():7.1f}[{np.percentile(h,2.5):.0f},{np.percentile(h,97.5):.0f}]   {ratio:6.2f}")
    print()

print("解读：")
print("  若 q0(丰富度，完全不看均匀度) 上海就已显著低 → 低多样性不是香农造的，是真实的")
print("  冷/热比随 q 增大而下降 → 均匀度差异在'加码'，但不是唯一来源")
