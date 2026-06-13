# module2_step2_stats.py — 网格级鸟类多样性指标统计
# 输入：ebird_clean.csv + sampling_clean.csv + grid_15km（GDB）
# 输出：grid_stats.csv
# 多样性指标：Shannon H（基于清单发现率）、物种数 S、Pielou J、Chao2
# EBD Plan A：cl_id = SAMPLING EVENT IDENTIFIER（精确清单计数）

import pandas as pd
import geopandas as gpd
import numpy as np
import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE    = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB          = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
CLEAN_CSV    = os.path.join(WORKSPACE, "data", "interim", "ebird_clean.csv")
SAMPLING_CSV = os.path.join(WORKSPACE, "data", "interim", "sampling_clean.csv")
GRID_SHP     = os.path.join(WORKSPACE, "data", "processed", "grid_15km.shp")
STATS_CSV    = os.path.join(WORKSPACE, "data", "interim", "grid_stats.csv")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── 导出网格为 Shapefile（供 geopandas 使用）─────────────────────────────────
if not os.path.exists(GRID_SHP):
    arcpy.conversion.FeatureClassToShapefile(
        Input_Features  = os.path.join(GDB, "grid_15km"),
        Output_Folder   = os.path.dirname(GRID_SHP)
    )
    print("✓ 网格导出为 shapefile")

# ── 读取数据 ──────────────────────────────────────────────────────────────────
print("读取观测数据…")
df = pd.read_csv(CLEAN_CSV, low_memory=False)
print(f"  观测记录：{len(df):,}，物种：{df['species'].nunique():,}，清单：{df['cl_id'].nunique():,}")

print("读取采样努力度数据…")
samp = pd.read_csv(SAMPLING_CSV, low_memory=False)
print(f"  有效 checklist：{len(samp):,}")

# ── 构建空间连接 ──────────────────────────────────────────────────────────────
print("构建空间连接（点 → 网格）…")
grid = gpd.read_file(GRID_SHP).to_crs("ESRI:102025")

gdf = gpd.GeoDataFrame(
    df,
    geometry = gpd.points_from_xy(df["decimalLongitude"], df["decimalLatitude"]),
    crs      = "EPSG:4326"
).to_crs(grid.crs)

joined = gpd.sjoin(gdf, grid[["FID_GRID", "geometry"]], how="inner", predicate="within")
print(f"  空间连接后保留：{len(joined):,} 条")

# ── 采样努力度网格汇总（来自 sampling 文件）───────────────────────────────────
# 将 sampling 文件的点也连接到网格
samp_gdf = gpd.GeoDataFrame(
    samp,
    geometry = gpd.points_from_xy(samp["longitude"], samp["latitude"]),
    crs      = "EPSG:4326"
).to_crs(grid.crs)

samp_joined = gpd.sjoin(samp_gdf, grid[["FID_GRID", "geometry"]], how="inner", predicate="within")

effort_stats = samp_joined.groupby("FID_GRID").agg(
    total_duration_min = ("duration_min", "sum"),
    mean_effort_km     = ("effort_km",    "mean"),
    mean_n_observers   = ("n_observers",  "mean"),
).reset_index()


# ── 多样性指标计算函数 ────────────────────────────────────────────────────────
def diversity_metrics(sub):
    """
    基于清单级 presence/absence 计算多样性指标。
    使用 cl_id（SAMPLING EVENT IDENTIFIER）精确计数清单。
    """
    cl_sp = sub.drop_duplicates(subset=["cl_id", "species"])

    n_cl = cl_sp["cl_id"].nunique()    # 精确清单数
    n_sp = cl_sp["species"].nunique()  # 物种数 S

    base = {
        "obs_count":        len(sub),
        "species_richness": n_sp,
        "cl_count":         n_cl,       # 精确清单数（EBD Plan A）
        "month_count":      sub["month"].nunique(),
        "observer_count":   sub["recordedBy"].nunique(),
        "H_shannon":        np.nan,
        "J_evenness":       np.nan,
        "chao2":            np.nan,
    }

    if n_cl < 5 or n_sp < 2:
        return pd.Series(base)

    # 每物种的发现率 pi（被检出的清单数 / 总清单数）
    freq = cl_sp.groupby("species")["cl_id"].nunique()
    pi   = freq / n_cl

    # Shannon 熵（基于发现率，非个体数；绕开 eBird 个体数不可靠的问题）
    H = float(-np.sum(pi * np.log(pi + 1e-15)))

    # Pielou 均匀度 J = H / ln(S)
    J = float(H / np.log(n_sp)) if n_sp > 1 else np.nan

    # Chao2 估计真实物种数（q1=仅1份清单检出，q2=恰好2份清单检出）
    q1 = int((freq == 1).sum())
    q2 = int((freq == 2).sum())
    if q2 > 0:
        chao2 = n_sp + (n_cl - 1) / n_cl * (q1 ** 2) / (2 * q2)
    else:
        chao2 = n_sp + (n_cl - 1) / n_cl * q1 * (q1 - 1) / 2.0

    base.update({"H_shannon": H, "J_evenness": J, "chao2": chao2})
    return pd.Series(base)


# ── 按网格分组计算 ────────────────────────────────────────────────────────────
print("计算多样性指标（按网格分组，稍候…）")
stats = joined.groupby("FID_GRID").apply(diversity_metrics).reset_index()
stats["low_obs"] = (stats["cl_count"] < 5).astype(int)

# 合并努力度指标
stats = stats.merge(effort_stats, on="FID_GRID", how="left")

# 字段说明（供后续 OLS 使用）
# cl_count           - 精确清单数（来自 SAMPLING EVENT IDENTIFIER）
# total_duration_min - 网格内总观测时长（分钟），来自 EBD sampling 文件
# mean_effort_km     - 平均观测距离（km）
# mean_n_observers   - 平均观测人数

stats.to_csv(STATS_CSV, index=False)

print(f"\n✓ 网格统计完成，共 {len(stats):,} 个网格")
print(f"  其中 cl_count ≥ 5 的有效网格：{(stats['cl_count'] >= 5).sum():,} 个")
print("\n多样性指标描述统计：")
print(stats[["species_richness", "H_shannon", "J_evenness", "chao2",
             "cl_count", "total_duration_min"]].describe().round(3).to_string())
print(f"\n✓ 输出：{STATS_CSV}")


