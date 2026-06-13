"""
split_gee_export.py — 将 GEE 导出的多波段 TIF 拆分为 7 个单波段文件
=====================================================================
前置条件：
  已从 Google Drive 下载 env_vars_eastern_china_1km_2021_2025.tif
  并放入 data/external/env_rasters/ 目录

波段顺序（由 get_env_data.py 的 GEE 导出决定）：
  1 = ndvi_mean    → ndvi_mean_2021_2025.tif
  2 = ndvi_std     → ndvi_std_2021_2025.tif
  3 = water_pct    → water_occurrence_gt50.tif
  4 = ntl_mean     → viirs_ntl_mean_2021_2025.tif
  5 = elev_mean    → srtm_elevation.tif
  6 = urban_pct    → esa_worldcover_urban_pct.tif
  7 = wetland_pct  → esa_worldcover_wetland_pct.tif

运行：
  python scripts/00_data_preparation/split_gee_export.py
"""

import os
from osgeo import gdal

gdal.UseExceptions()

WORK_DIR    = r"C:\Users\25316\Desktop\空间分析\小项目"
ENV_DIR     = os.path.join(WORK_DIR, "data", "external", "env_rasters")
INPUT_TIF   = os.path.join(ENV_DIR, "env_vars_eastern_china_1km_2021_2025.tif")

# 波段索引（1-based）→ 输出文件名
BAND_MAP = {
    1: "ndvi_mean_2021_2025.tif",
    2: "ndvi_std_2021_2025.tif",
    3: "water_occurrence_gt50.tif",
    4: "viirs_ntl_mean_2021_2025.tif",
    5: "srtm_elevation.tif",
    6: "esa_worldcover_urban_pct.tif",
    7: "esa_worldcover_wetland_pct.tif",
}

if not os.path.exists(INPUT_TIF):
    raise FileNotFoundError(
        f"找不到 GEE 导出文件：\n  {INPUT_TIF}\n"
        "请先从 Google Drive 下载 env_vars_eastern_china_1km_2021_2025.tif 到上述路径。"
    )

src = gdal.Open(INPUT_TIF, gdal.GA_ReadOnly)
n_bands = src.RasterCount
print(f"输入文件：{INPUT_TIF}")
print(f"波段总数：{n_bands}（期望 7）")

if n_bands < 7:
    raise ValueError(f"波段数不足 7，实际 {n_bands}。请检查 GEE 导出是否完整。")

driver = gdal.GetDriverByName("GTiff")

for band_idx, out_name in BAND_MAP.items():
    out_path = os.path.join(ENV_DIR, out_name)

    # 使用 gdal.Translate 提取单波段，保留地理参考
    gdal.Translate(
        out_path,
        src,
        bandList=[band_idx],
        creationOptions=["COMPRESS=LZW", "TILED=YES"],
    )
    print(f"  ✓ 波段 {band_idx} → {out_name}")

src = None
print(f"\n拆分完成，共 {len(BAND_MAP)} 个文件，输出目录：{ENV_DIR}")
print("\n下一步：")
print("  1. 在 ArcGIS Pro 中关闭相关图层（避免 GDB 独占锁）")
print("  2. 运行 scripts/04_environment_module/module4_step1_zonal.py")
