# diag_coldspot.py — 诊断冷热点：上海冷点是真实生态信号还是高观测端模型假象？
import arcpy, os, numpy as np

WORKSPACE = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB       = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS        = os.path.join(GDB, "grid_hotspot2")

# 拉全字段 + 质心经纬度（投影坐标转回经纬便于识别地区）
flds = ["cl_count", "H_shannon", "Residual", "Gi_Bin", "J_evenness", "grid_type",
        "SHAPE@XY"]
rows = []
sr_geo = arcpy.SpatialReference(4326)
with arcpy.da.SearchCursor(HS, flds, spatial_reference=sr_geo) as cur:
    for r in cur:
        cl, H, res, gi, J, gt, (x, y) = r
        rows.append((cl, H, res, gi, J, gt, x, y))

cl = np.array([r[0] for r in rows], float)
H  = np.array([r[1] for r in rows], float)
res= np.array([r[2] for r in rows], float)
gi = np.array([r[3] if r[3] is not None else 0 for r in rows], float)
J  = np.array([r[4] for r in rows], float)
lon= np.array([r[6] for r in rows], float)
lat= np.array([r[7] for r in rows], float)
n = len(rows)
print(f"参与分析网格数: {n}")
print(f"cl_count: min={np.nanmin(cl):.0f} max={np.nanmax(cl):.0f} median={np.nanmedian(cl):.0f}")

# 1) 残差是否与观测努力系统相关？（理想：r≈0，若负相关→高努力端被系统低估→冷点假象嫌疑）
logcl = np.log(cl + 1)
mask = np.isfinite(res) & np.isfinite(logcl)
r_res_logcl = np.corrcoef(res[mask], logcl[mask])[0, 1]
print(f"\n[1] 残差 vs log(cl+1) 相关系数: {r_res_logcl:+.3f}")
print("    解读: 接近0=模型无系统偏差; 显著负=高观测端被系统低估(冷点可能是假象)")

# 2) 高观测端(cl前10%)的残差分布
hi = cl >= np.nanpercentile(cl, 90)
print(f"\n[2] 观测努力前10%网格 (n={hi.sum()}, cl≥{np.nanpercentile(cl,90):.0f}):")
print(f"    平均残差 = {np.nanmean(res[hi]):+.3f}  (全体均值≈{np.nanmean(res):+.3f})")
print(f"    其中残差<0 占比 = {np.mean(res[hi]<0)*100:.0f}%")

# 3) 冷点 / 热点 各自的观测努力与位置
for label, m in [("冷点", gi <= -3), ("热点", gi >= 3)]:
    if m.sum() == 0:
        print(f"\n[3] {label}: 0 格"); continue
    print(f"\n[3] {label} (n={m.sum()}):")
    print(f"    cl_count: 中位数={np.nanmedian(cl[m]):.0f}  范围={np.nanmin(cl[m]):.0f}-{np.nanmax(cl[m]):.0f}")
    print(f"    在全体cl分布中的百分位(中位): {(cl[m].mean()>cl).mean()*100:.0f}%")
    print(f"    H_shannon 中位数={np.nanmedian(H[m]):.2f}")
    print(f"    经度范围={np.nanmin(lon[m]):.2f}-{np.nanmax(lon[m]):.2f}  纬度范围={np.nanmin(lat[m]):.2f}-{np.nanmax(lat[m]):.2f}")

# 4) H 与 cl 的关系是否在高端饱和（log线性是否失配）
# 分箱看 H 随 cl 增长的边际变化
print(f"\n[4] H_shannon 随观测努力的分箱均值（看是否饱和）:")
qs = [0, 25, 50, 75, 90, 100]
edges = np.nanpercentile(cl, qs)
for i in range(len(qs)-1):
    b = (cl >= edges[i]) & (cl <= edges[i+1])
    if b.sum() > 0:
        print(f"    cl[{edges[i]:.0f}-{edges[i+1]:.0f}] (P{qs[i]}-P{qs[i+1]}): "
              f"H均值={np.nanmean(H[b]):.2f}  n={b.sum()}")
