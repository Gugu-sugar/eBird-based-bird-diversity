r"""
get_env_data_v2.py — 模块4 第二批解释变量 GEE 导出
=====================================================
背景：模块4 v1（5 个宽尺度均值变量）OLS Adj R²≈0.05，仅湿地显著。
报告 6.2 明确指出盈余空间结构来自模型外、且空间结构化的因素，建议下一步纳入：
  - 潮间带/滩涂面积、海岸线距离（沿海水鸟核心栖息地）
  - 土地覆盖异质性（地类香农指数，生境镶嵌）
  - 保护地分布

本脚本按"原来的路线"导出 4 个新变量为一个 4 波段 1km TIF 到 Google Drive，
后续 split → zonal → VIF → OLS/GWR/RF 与 v1 完全一致。

波段顺序（split_gee_export_v2.py 依赖）：
  1 = tidal_pct    潮间带比例（%）        Murray Global Intertidal v1.1
  2 = coast_dist   距海岸线距离（km）     ETOPO1 海洋掩膜距离变换
  3 = lc_shannon   地类香农异质性         ESA WorldCover v200
  4 = pa_pct       保护地覆盖比例（%）    WCMC WDPA polygons

运行：
  .\tools\arcgis_python.bat scripts\00_data_preparation\get_env_data_v2.py
"""

import ee

GEE_PROJECT  = "clever-airship-499306-j6"
DRIVE_FOLDER = "GIS_BirdProject"
DESC         = "env_vars_new4_eastern_china_1km"

# 研究区（与 v1 get_env_data.py 一致的宽泛矩形，精确裁剪由 ArcGIS 用 shp 完成）
LON_MIN, LON_MAX = 108, 123
LAT_MIN, LAT_MAX = 18, 42
SCALE = 1000                       # 导出分辨率 1km，与 v1 一致
CRS   = "EPSG:4326"
CRS_M = "EPSG:4528"                # CGCS2000 Albers（米制），用于距离变换

ee.Initialize(project=GEE_PROJECT)
roi = ee.Geometry.Rectangle([LON_MIN, LAT_MIN, LON_MAX, LAT_MAX])

# ── 1) 潮间带比例 tidal_pct ───────────────────────────────────────────────────
# Murray Global Intertidal Change v1.1：11 个时期，band 'classification'，
# 像元=1 表示该时期被识别为潮间带。取全部时期并集 = 潜在潮滩生境（更稳健，
# 因潮滩位置年际摆动）。30m 原生 → 1km 求比例。
murray   = ee.ImageCollection("UQ/murray/Intertidal/v1_1/global_intertidal")
proj30   = murray.first().projection()                          # Murray 原生投影
# 多期 .max() 合成会丢失默认投影，reduceResolution 前必须 setDefaultProjection
tidal_bin = (murray.map(lambda i: i.unmask(0).gt(0)).max()
             .setDefaultProjection(proj30))                     # 0/1 @30m
tidal_pct = (tidal_bin
             .reduceResolution(ee.Reducer.mean(), maxPixels=4096)
             .reproject(crs=CRS, scale=SCALE)
             .multiply(100)
             .rename("tidal_pct")
             .toFloat())

# ── 2) 距海岸线距离 coast_dist（km）───────────────────────────────────────────
# ETOPO1 bedrock<0 视为海洋。距离变换在 5km 米制网格上做（距岸线用于 20km zonal，
# 5km 精度足够，且把 fastDistanceTransform 计算量降一个量级）。
# fastDistanceTransform 返回平方距离(单位=像素)；@5km 像素 → ×5 得 km。
DIST_SCALE = 5000
ocean5k = (ee.Image("NOAA/NGDC/ETOPO1").select("bedrock").lt(0)
           .reproject(crs=CRS_M, scale=DIST_SCALE))
coast_dist = (ocean5k.selfMask()                             # 海=1，陆地 masked
              .fastDistanceTransform(512, "pixels")          # 平方距离(像素), 半径2560km
              .sqrt()                                        # 距离(像素)
              .multiply(DIST_SCALE / 1000.0)                 # 像素 → km
              .reproject(crs=CRS_M, scale=DIST_SCALE)
              .rename("coast_dist")
              .toFloat())

# ── 3) 地类香农异质性 lc_shannon ──────────────────────────────────────────────
# MODIS MCD12Q1 LC_Type1（500m，IGBP 17 类，2021 年度）。在 2.5km 邻域窗口内对
# 每类比例 p_c 计算香农熵 H = -Σ p_c·ln(p_c)，反映景观生境镶嵌/多样性。
# 换用 500m 源（而非 ESA 10m）：10m 做 1km 聚合在 GEE 会超内存且导出极慢；
# 景观异质性指标本不需要 10m，500m 邻域卷积秒级且语义完全够。
modis = (ee.ImageCollection("MODIS/061/MCD12Q1")
         .filterDate("2021-01-01", "2022-01-01").first().select("LC_Type1"))
kernel = ee.Kernel.square(radius=2500, units="meters")            # 2.5km 邻域 ≈ 5×5 像元
shannon = ee.Image.constant(0).toFloat()
for c in range(1, 18):                                            # IGBP 类 1–17
    p = modis.eq(c).reduceNeighborhood(ee.Reducer.mean(), kernel)
    term = (p.multiply(p.log()).multiply(-1)                      # -p·ln p
            .updateMask(p.gt(0)).unmask(0))
    shannon = shannon.add(term)
lc_shannon = shannon.rename("lc_shannon").toFloat()

# ── 4) 保护地覆盖比例 pa_pct（%）──────────────────────────────────────────────
# WCMC WDPA 当前多边形 → 100m 二值栅格 → 1km 内覆盖比例。
wdpa = ee.FeatureCollection("WCMC/WDPA/current/polygons").filterBounds(roi)
pa_bin = (ee.Image(0).byte().paint(wdpa, 1)
          .reproject(crs=CRS, scale=100))                          # 100m 0/1
pa_pct = (pa_bin
          .reduceResolution(ee.Reducer.mean(), maxPixels=4096)
          .reproject(crs=CRS, scale=SCALE)
          .multiply(100)
          .rename("pa_pct")
          .toFloat())

# ── 合并 4 波段并提交导出 ─────────────────────────────────────────────────────
stack = (tidal_pct
         .addBands(coast_dist)
         .addBands(lc_shannon)
         .addBands(pa_pct)
         .clip(roi))

task = ee.batch.Export.image.toDrive(
    image       = stack,
    description = DESC,
    folder      = DRIVE_FOLDER,
    scale       = SCALE,
    region      = roi,
    crs         = CRS,
    maxPixels   = 1e13,
    fileFormat  = "GeoTIFF",
)
task.start()

print("✓ GEE 导出任务已提交")
print(f"  任务 ID : {task.id}")
print(f"  目标    : Google Drive → {DRIVE_FOLDER}/{DESC}.tif")
print(f"  波段    : 1=tidal_pct 2=coast_dist 3=lc_shannon 4=pa_pct")
print(f"  分辨率  : {SCALE} m，CRS: {CRS}")
print(f"  监控    : https://code.earthengine.google.com/tasks")
print(f"  状态    : {task.status().get('state')}")
