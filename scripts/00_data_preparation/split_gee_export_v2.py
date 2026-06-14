"""
split_gee_export_v2.py — 将第二批 GEE 导出的 4 波段 TIF 拆分为单波段文件
=====================================================================
前置：已从 Google Drive 下载 env_vars_new4_eastern_china_1km.tif
      到 data/external/env_rasters/

波段顺序（由 get_env_data_v2.py 决定）：
  1 = tidal_pct    → tidal_flat_pct.tif      潮间带比例(%)
  2 = coast_dist   → coast_distance_km.tif   距海岸线距离(km)
  3 = lc_shannon   → lc_shannon.tif          地类香农异质性
  4 = pa_pct       → wdpa_pct.tif            保护地覆盖比例(%)

运行：
  .\tools\arcgis_python.bat scripts\00_data_preparation\split_gee_export_v2.py
"""

import os
from osgeo import gdal

gdal.UseExceptions()

WORK_DIR  = r"C:\Users\25316\Desktop\空间分析\小项目"
ENV_DIR   = os.path.join(WORK_DIR, "data", "external", "env_rasters")
INPUT_TIF = os.path.join(ENV_DIR, "env_vars_new4_eastern_china_1km.tif")

BAND_MAP = {
    1: "tidal_flat_pct.tif",
    2: "coast_distance_km.tif",
    3: "lc_shannon.tif",
    4: "wdpa_pct.tif",
}

if not os.path.exists(INPUT_TIF):
    raise FileNotFoundError(
        f"找不到 GEE 导出文件：\n  {INPUT_TIF}\n"
        "请先从 Google Drive 下载 env_vars_new4_eastern_china_1km.tif 到上述路径。"
    )

src = gdal.Open(INPUT_TIF, gdal.GA_ReadOnly)
n_bands = src.RasterCount
print(f"输入文件：{INPUT_TIF}")
print(f"波段总数：{n_bands}（期望 4）")
if n_bands < 4:
    raise ValueError(f"波段数不足 4，实际 {n_bands}。请检查 GEE 导出是否完整。")

for band_idx, out_name in BAND_MAP.items():
    out_path = os.path.join(ENV_DIR, out_name)
    gdal.Translate(out_path, src, bandList=[band_idx],
                   creationOptions=["COMPRESS=LZW", "TILED=YES"])
    print(f"  ✓ 波段 {band_idx} → {out_name}")

src = None
print(f"\n拆分完成，共 {len(BAND_MAP)} 个文件。")
print("下一步：运行 scripts/04_environment_module/module4_step1_zonal.py（已含新变量）")
