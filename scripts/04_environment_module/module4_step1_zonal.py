# module4_step1_zonal.py — 环境变量重投影 + Zonal Statistics 提取到网格
# 依赖：ArcGIS Pro（ArcPy Spatial Analyst）
# 运行前提：env_rasters/ 目录下已有各环境栅格（来自 GEE 导出或手动下载）

import arcpy
from arcpy.sa import ZonalStatisticsAsTable
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS_OUT     = os.path.join(WORKSPACE, "outputs", "module2_rerun",
                          "module2_12km_areaM_allyear_effort_cl5.gpkg")
GPKG_LAYER = os.path.join(HS_OUT, "module2_12km_areaM_allyear_effort_cl5")
ENV_DIR    = os.path.join(WORKSPACE, "data", "external", "env_rasters")

# zone 用的 GDB 中间层（GPKG 的 FID_GRID 是 BigInteger，ZonalStats 不认）
ZONE_FC    = os.path.join(GDB, "grid_zone_ref")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True
arcpy.CheckOutExtension("Spatial")
SR_ALBERS = arcpy.SpatialReference(102025)  # 匹配新12km网格 ESRI:102025（Asia North Albers）

# ── 准备 zone 参考图层（GPKG → GDB，BigInteger → Long）────────────────────────
# ZonalStatisticsAsTable 要求 zone field 为 Long/Short/String，不接受 BigInteger
print("准备 zone 参考图层...")
arcpy.management.CopyFeatures(GPKG_LAYER, ZONE_FC)
arcpy.management.AddField(ZONE_FC, "ZONE_ID", "LONG")
arcpy.management.CalculateField(ZONE_FC, "ZONE_ID", "!FID_GRID!", "PYTHON3")
print(f"  zone 参考图层就绪：{ZONE_FC}（ZONE_ID = FID_GRID，类型 Long）")

# ── 环境变量文件名映射 ────────────────────────────────────────────────────────
env_rasters = {
    "ndvi_mean":   "ndvi_mean_2021_2025.tif",
    "ndvi_std":    "ndvi_std_2021_2025.tif",
    "water_pct":   "water_occurrence_gt50.tif",
    "elev_mean":   "srtm_elevation.tif",
    "ntl_mean":    "viirs_ntl_mean_2021_2025.tif",
    "wetland_pct": "esa_worldcover_wetland_pct.tif",
    "urban_pct":   "esa_worldcover_urban_pct.tif",
    # ── 第二批解释变量（get_env_data_v2.py → split_gee_export_v2.py 产出）──
    # 报告6.2 建议纳入：沿海核心栖息地 + 生境异质性 + 保护地
    "tidal_pct":   "tidal_flat_pct.tif",      # 潮间带比例(%) Murray
    "coast_dist":  "coast_distance_km.tif",   # 距海岸线距离(km) ETOPO1
    "lc_shannon":  "lc_shannon.tif",          # 地类香农异质性 WorldCover
    "pa_pct":      "wdpa_pct.tif",            # 保护地覆盖比例(%) WDPA
}

# ── 逐变量：重投影 → Zonal Statistics → Join 回 GPKG ─────────────────────────
joined_ok = []
skipped   = []

for var_name, tif_name in env_rasters.items():
    tif_path = os.path.join(ENV_DIR, tif_name)

    if not arcpy.Exists(tif_path):
        print(f"  ⚠ 缺少栅格：{tif_name}，跳过 {var_name}")
        skipped.append(var_name)
        continue

    proj_ras = os.path.join(GDB, f"ras_{var_name}")
    zs_table = os.path.join(GDB, f"zs_{var_name}")

    # 重投影到 CGCS2000 Albers
    arcpy.management.ProjectRaster(
        in_raster       = tif_path,
        out_raster      = proj_ras,
        out_coor_system = SR_ALBERS,
        resampling_type = "BILINEAR"
    )

    # Zonal Statistics（zone = ZONE_FC，zone_field = ZONE_ID Long 类型）
    ZonalStatisticsAsTable(
        in_zone_data    = ZONE_FC,
        zone_field      = "ZONE_ID",
        in_value_raster = proj_ras,
        out_table       = zs_table,
        statistics_type = "MEAN"
    )
    # zs_table 有字段：ZONE_ID, COUNT, AREA, MEAN
    # ZONE_ID 值 == FID_GRID 值，用于 join 回 GPKG

    # Join MEAN 字段回 GPKG（FID_GRID=BigInteger 匹配 ZONE_ID=Long，值相同）
    existing = {f.name for f in arcpy.ListFields(GPKG_LAYER)}
    if var_name in existing:
        arcpy.management.DeleteField(GPKG_LAYER, var_name)

    arcpy.management.JoinField(
        in_data    = GPKG_LAYER,
        in_field   = "FID_GRID",
        join_table = zs_table,
        join_field = "ZONE_ID",
        fields     = ["MEAN"]
    )
    # AlterField 在 GPKG 上不支持；改用 AddField + CalculateField + DeleteField
    arcpy.management.AddField(GPKG_LAYER, var_name, "DOUBLE")
    arcpy.management.CalculateField(GPKG_LAYER, var_name, "!MEAN!", "PYTHON3")
    arcpy.management.DeleteField(GPKG_LAYER, "MEAN")
    joined_ok.append(var_name)
    print(f"  ✓ {var_name} Join 完成")

print(f"\n✓ 环境变量提取完成：{len(joined_ok)} 个成功，{len(skipped)} 个跳过")
if skipped:
    print(f"  跳过的变量：{skipped}")

