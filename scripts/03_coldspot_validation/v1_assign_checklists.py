# v1_assign_checklists.py — 把观测点落入 22 个目标网格，导出清单-物种表
# 仅对目标格做空间连接（22 个多边形），快
# 输出：outputs/coldspot_validation/checklist_species_target.csv  [cl_id, species, FID_GRID, group]
import pandas as pd
import geopandas as gpd
import os

WS   = r"C:\Users\25316\Desktop\空间分析\小项目"
CSV  = os.path.join(WS, "data", "interim", "ebird_clean.csv")
GRID = os.path.join(WS, "data", "processed", "grid_15km.shp")
TGT  = os.path.join(WS, "outputs", "coldspot_validation", "target_cells.csv")
OUT  = os.path.join(WS, "outputs", "coldspot_validation", "checklist_species_target.csv")

# 目标格
tgt = pd.read_csv(TGT)
tgt_ids = set(tgt["FID_GRID"].astype(int))
grp_map = dict(zip(tgt["FID_GRID"].astype(int), tgt["group"]))
print(f"目标网格 {len(tgt_ids)} 个")

# 仅保留目标格的几何
grid = gpd.read_file(GRID).to_crs("ESRI:102025")
grid = grid[grid["FID_GRID"].astype(int).isin(tgt_ids)][["FID_GRID", "geometry"]].copy()
grid["FID_GRID"] = grid["FID_GRID"].astype(int)
print(f"目标格几何载入 {len(grid)} 个")

# 观测点
print("读取观测数据…")
df = pd.read_csv(CSV, low_memory=False, usecols=["species", "decimalLongitude",
                                                 "decimalLatitude", "cl_id"])
print(f"  观测记录 {len(df):,}")

gdf = gpd.GeoDataFrame(
    df, geometry=gpd.points_from_xy(df["decimalLongitude"], df["decimalLatitude"]),
    crs="EPSG:4326").to_crs(grid.crs)

print("空间连接（仅 22 格）…")
j = gpd.sjoin(gdf, grid, how="inner", predicate="within")
j["group"] = j["FID_GRID"].map(grp_map)
out = j[["cl_id", "species", "FID_GRID", "group"]].drop_duplicates()
out.to_csv(OUT, index=False, encoding="utf-8-sig")

print(f"✓ 落格观测 {len(out):,} 条 → {OUT}")
for g in ["coldspot_shanghai", "hotspot_bohai"]:
    sub = out[out["group"] == g]
    print(f"  {g:<18} 清单 {sub['cl_id'].nunique():>5}  物种 {sub['species'].nunique():>4}  记录 {len(sub):>6}")
