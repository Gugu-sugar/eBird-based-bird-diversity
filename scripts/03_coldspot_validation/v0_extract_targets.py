# v0_extract_targets.py — 提取冷点/热点目标网格
# 冷点：Gi_Bin <= -3   热点：Gi_Bin >= 3（与诊断口径一致）
# 输出：outputs/coldspot_validation/target_cells.csv（FID_GRID, group, Gi_Bin, cl_count, lon, lat）
import arcpy, os, csv

WORKSPACE = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB       = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS        = os.path.join(GDB, "grid_hotspot2")
OUT       = os.path.join(WORKSPACE, "outputs", "coldspot_validation", "target_cells.csv")

sr_geo = arcpy.SpatialReference(4326)
rows = []
with arcpy.da.SearchCursor(HS, ["FID_GRID", "Gi_Bin", "cl_count", "H_shannon", "SHAPE@XY"],
                           spatial_reference=sr_geo) as cur:
    for fid, gi, cl, H, (x, y) in cur:
        if gi is None:
            continue
        if gi <= -3:
            grp = "coldspot_shanghai"
        elif gi >= 3:
            grp = "hotspot_bohai"
        else:
            continue
        rows.append([int(fid), grp, int(gi), None if cl is None else int(cl),
                     round(H, 3) if H is not None else None, round(x, 4), round(y, 4)])

with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["FID_GRID", "group", "Gi_Bin", "cl_count", "H_shannon", "lon", "lat"])
    w.writerows(rows)

n_cold = sum(1 for r in rows if r[1] == "coldspot_shanghai")
n_hot  = sum(1 for r in rows if r[1] == "hotspot_bohai")
print(f"✓ 冷点 {n_cold} 格，热点 {n_hot} 格 → {OUT}")
for r in rows:
    print(f"  FID={r[0]:>5}  {r[1]:<18} Gi={r[2]:+d}  cl={r[3]:>5}  H={r[4]}  ({r[5]},{r[6]})")
