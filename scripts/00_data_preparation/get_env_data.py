"""
辅助环境数据获取脚本
====================
分两部分：
  Part A — 无需账号，直接用 aws CLI / Python requests 下载（ESA WorldCover、SRTM）
  Part B — 需 GEE 账号，用 earthengine-api 导出（NDVI、水体、夜间灯光）

依赖安装：
  pip install earthengine-api requests boto3
  # aws CLI: https://aws.amazon.com/cli/ （安装后不需要配置 credentials）
"""

import os
import subprocess
import math

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORK_DIR  = r"C:\Users\25316\Desktop\空间分析\小项目"
ENV_DIR   = os.path.join(WORK_DIR, "data", "external", "env_rasters")
os.makedirs(ENV_DIR, exist_ok=True)

# aws CLI 实际安装路径（已确认在此位置）
AWS_CMD = r"C:\Program Files\Amazon\AWSCLIV2\aws.exe"

# ── 研究区范围 ─────────────────────────────────────────────────────────────────
# study_area.shp 已到位（data/boundaries/），坐标系 EPSG:4490，市级面要素。
# 覆盖 10 省市沿海城市：北京、天津、河北、辽宁、上海、江苏、浙江、山东、福建、广东。
# 如已安装 geopandas，可改用以下代码从 shp 精确读取下载范围（推荐）：
#   import geopandas as gpd
#   _b = gpd.read_file(os.path.join(WORK_DIR,"data","boundaries","study_area.shp")).total_bounds
#   LON_MIN, LON_MAX, LAT_MIN, LAT_MAX = float(_b[0]), float(_b[2]), float(_b[1]), float(_b[3])
# 当前使用覆盖 10 省范围的宽泛矩形（实际 Clip 由 ArcGIS 用 shp 精确裁剪完成）：
LON_MIN, LON_MAX = 108, 123
LAT_MIN, LAT_MAX = 18, 42


# ════════════════════════════════════════════════════════════════════════════════
# Part A：免账号直接下载
# ════════════════════════════════════════════════════════════════════════════════

def download_esa_worldcover():
    """
    ESA WorldCover 2021 v200（10 m 分辨率，免账号 AWS S3）
    Tile 命名规则：ESA_WorldCover_10m_2021_v200_<N/S><lat>_<E/W><lon>_Map.tif
    每个 tile 覆盖 3°×3°，需要下载覆盖研究区的所有 tile。
    """
    print("\n=== Part A1: ESA WorldCover 2021 ===")

    # 计算覆盖研究区的所有 3°×3° tile 起始坐标
    lat_starts = range(int(math.floor(LAT_MIN / 3)) * 3,
                       int(math.ceil(LAT_MAX  / 3)) * 3, 3)
    lon_starts = range(int(math.floor(LON_MIN / 3)) * 3,
                       int(math.ceil(LON_MAX  / 3)) * 3, 3)

    bucket  = "esa-worldcover"
    version = "v200/2021/map/ESA_WorldCover_10m_2021_v200_60deg_macrotile_"
    downloaded = []

    for lat in lat_starts:
        for lon in lon_starts:
            # tile 文件名格式
            lat_str = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}"
            lon_str = f"{'E' if lon >= 0 else 'W'}{abs(lon):03d}"
            fname   = f"ESA_WorldCover_10m_2021_v200_{lat_str}{lon_str}_Map.tif"
            # S3 路径（每个 tile 存于对应的 60°×60° macrotile 目录下）
            mac_lat = int(math.floor(lat / 60)) * 60
            mac_lon = int(math.floor(lon / 60)) * 60
            mac_lat_str = f"{'N' if mac_lat >= 0 else 'S'}{abs(mac_lat):02d}"
            mac_lon_str = f"{'E' if mac_lon >= 0 else 'W'}{abs(mac_lon):03d}"
            s3_key  = (f"v200/2021/map/ESA_WorldCover_10m_2021_v200_60deg_macrotile_"
                       f"{mac_lat_str}{mac_lon_str}/{fname}")
            out_file = os.path.join(ENV_DIR, "worldcover", fname)
            os.makedirs(os.path.dirname(out_file), exist_ok=True)

            if os.path.exists(out_file):
                print(f"  已存在，跳过: {fname}")
                downloaded.append(out_file)
                continue

            cmd = [AWS_CMD, "s3", "cp",
                   f"s3://{bucket}/{s3_key}", out_file,
                   "--no-sign-request", "--region", "eu-central-1"]
            print(f"  下载: {fname}")
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                downloaded.append(out_file)
                print(f"    ✓ 成功")
            else:
                print(f"    ✗ 失败: {result.stderr.strip()}")

    print(f"\nESA WorldCover 下载完成，共 {len(downloaded)} 个 tile")
    print("后续在 ArcGIS 中用 Mosaic To New Raster 合并，再裁剪到研究区")
    return downloaded


def download_srtm():
    """
    SRTM 30m DEM（免账号，OpenTopography AWS S3）
    Tile 命名：SRTM_GL1_srtm_<N/S><lat>_<E/W><lon>.hgt（1°×1° tile）
    参考：https://portal.opentopography.org/raster?opentopoID=OTSRTM.082015.4326.1
    """
    print("\n=== Part A2: SRTM 30m DEM（OpenTopography）===")

    # OpenTopography S3 路径前缀
    S3_BASE = "s3://opentopography.s3.sdsc.edu/raster/SRTM_GL1/SRTM_GL1_srtm"

    lat_range = range(LAT_MIN, LAT_MAX + 1)
    lon_range = range(LON_MIN, LON_MAX + 1)
    downloaded = []

    for lat in lat_range:
        for lon in lon_range:
            lat_str = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}"
            lon_str = f"{'E' if lon >= 0 else 'W'}{abs(lon):03d}"
            fname    = f"{lat_str}{lon_str}.hgt"
            # OpenTopography 按纬度分组
            lat_dir  = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}"
            s3_path  = f"{S3_BASE}/{lat_dir}/{fname}"
            out_file = os.path.join(ENV_DIR, "srtm", fname)
            os.makedirs(os.path.dirname(out_file), exist_ok=True)

            if os.path.exists(out_file):
                print(f"  已存在，跳过: {fname}")
                downloaded.append(out_file)
                continue

            cmd = [AWS_CMD, "s3", "cp", s3_path, out_file, "--no-sign-request"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                downloaded.append(out_file)
                print(f"  ✓ {fname}")
            else:
                # 部分 tile 可能不存在（海洋区域），跳过
                pass

    print(f"\nSRTM 下载完成，共 {len(downloaded)} 个 tile")
    print("后续在 ArcGIS 中: Mosaic → Project Raster(CGCS2000 Albers) → Clip")
    return downloaded


# ════════════════════════════════════════════════════════════════════════════════
# Part B：Google Earth Engine Python API 导出
# 需先安装并认证：pip install earthengine-api  →  earthengine authenticate
# ════════════════════════════════════════════════════════════════════════════════

def export_gee_vars(gee_project: str, drive_folder: str = "GIS_BirdProject"):
    """
    通过 GEE Python API 导出：NDVI、水体比例、夜间灯光、坡度
    所有变量统一导出为 1 km 分辨率，供 ArcGIS Zonal Statistics 使用。

    参数：
        gee_project  : 你的 GEE Cloud Project ID
        drive_folder : Google Drive 中的目标文件夹名
    """
    try:
        import ee
    except ImportError:
        print("请先安装: pip install earthengine-api")
        return

    print("\n=== Part B: Google Earth Engine 导出 ===")
    print("正在初始化 GEE…")

    ee.Authenticate()           # 首次运行会打开浏览器授权
    ee.Initialize(project=gee_project)

    # 研究区
    study_area = ee.Geometry.Rectangle([LON_MIN, LAT_MIN, LON_MAX, LAT_MAX])

    START = "2021-01-01"
    END   = "2025-12-31"
    SCALE = 1000   # 导出分辨率 1 km

    # ── NDVI（MODIS Terra MOD13A3，月合成 1 km）────────────────────────
    ndvi_col  = (ee.ImageCollection("MODIS/061/MOD13A3")
                 .filterDate(START, END)
                 .select("NDVI")
                 .map(lambda img: img.multiply(0.0001)
                      .copyProperties(img, ["system:time_start"])))
    ndvi_mean = ndvi_col.mean().rename("ndvi_mean")
    ndvi_std  = ndvi_col.reduce(ee.Reducer.stdDev()).rename("ndvi_std")
    # CV 在 ArcPy 里算（ndvi_std / ndvi_mean），此处只导出 mean 和 std

    # ── JRC 水体（永久水体出现频率 > 50% 视为水体，得到 0/1 掩膜）──────
    gsw       = ee.Image("JRC/GSW1_4/GlobalSurfaceWater")
    water_pct = (gsw.select("occurrence")
                 .divide(100)          # 0–1 浮点
                 .rename("water_pct"))

    # ── VIIRS 夜间灯光年均值 ─────────────────────────────────────────────
    # 注：EOG 直接下载需注册，GEE 内无需账号
    ntl_col  = (ee.ImageCollection("NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG")
                .filterDate(START, END)
                .select("avg_rad"))
    ntl_mean = ntl_col.mean().rename("ntl_mean")
    # 注：END=2025-12 时 VIIRS 最新月份视 GEE 数据更新情况而定

    # ── 高程（SRTM 30m DEM，直接导出高程值供 elev_mean 使用）─────────────
    # 注：不导出坡度，因 module4_step3_vif.py 候选变量为 elev_mean 而非 slope
    dem      = ee.Image("USGS/SRTMGL1_003")
    elev_mean = dem.select("elevation").rename("elev_mean")

    # ── ESA WorldCover 2021：各类别面积比例 ─────────────────────────────
    # class 50=建筑，class 90=湿地
    lc = ee.ImageCollection("ESA/WorldCover/v200").first()
    urban_pct   = lc.eq(50).rename("urban_pct")
    wetland_pct = lc.eq(90).rename("wetland_pct")

    # ── 合并为 7 波段影像（波段顺序与 split_gee_export.py 保持一致）────────
    # 波段顺序: 1=ndvi_mean 2=ndvi_std 3=water_pct 4=ntl_mean
    #           5=elev_mean 6=urban_pct 7=wetland_pct
    # 注：各数据源类型不一（Float32/Int16/Uint8），统一转 Float32 避免导出报错
    stack = (ndvi_mean.toFloat()
             .addBands(ndvi_std.toFloat())
             .addBands(water_pct.toFloat())
             .addBands(ntl_mean.toFloat())
             .addBands(elev_mean.toFloat())
             .addBands(urban_pct.multiply(100).toFloat().rename("urban_pct"))
             .addBands(wetland_pct.multiply(100).toFloat().rename("wetland_pct")))

    # ── 提交导出任务 ──────────────────────────────────────────────────────
    task = ee.batch.Export.image.toDrive(
        image       = stack.clip(study_area),
        description = "env_vars_eastern_china_1km_2021_2025",
        folder      = drive_folder,
        scale       = SCALE,
        region      = study_area,
        crs         = "EPSG:4326",
        maxPixels   = 1e13,
        fileFormat  = "GeoTIFF"
    )
    task.start()

    print(f"✓ GEE 导出任务已提交")
    print(f"  任务 ID : {task.id}")
    print(f"  目标    : Google Drive → {drive_folder}/env_vars_eastern_china_1km_2021_2025.tif")
    print(f"  分辨率  : {SCALE} m，CRS: EPSG:4326")
    print(f"  波段    : 1=ndvi_mean 2=ndvi_std 3=water_pct 4=ntl_mean")
    print(f"            5=elev_mean 6=urban_pct 7=wetland_pct")
    print(f"\n  监控进度: https://code.earthengine.google.com/tasks")
    print(f"  完成后从 Google Drive 下载 TIF，放入 data/external/env_rasters/，")
    print(f"  再运行 scripts/00_data_preparation/split_gee_export.py 拆分波段")
    print(f"  或在 Python 中: task.status()")

    return task


# ════════════════════════════════════════════════════════════════════════════════
# 下载完成后的 ArcPy 后处理提示
# ════════════════════════════════════════════════════════════════════════════════

POST_PROCESS_GUIDE = """
下载完成后在 ArcGIS Pro（ArcPy）中的处理步骤
=============================================

1. SRTM DEM（.hgt 文件）
   arcpy.management.MosaicToNewRaster(srtm_tiles, gdb, "dem_raw", ...)
   arcpy.management.ProjectRaster("dem_raw", "dem_albers", SR_ALBERS, "BILINEAR")
   arcpy.sa.Slope("dem_albers") → 保存为 "slope_albers"
   arcpy.management.Clip("dem_albers", study_shp, "dem_clip")

2. ESA WorldCover tiles（.tif 文件）
   arcpy.management.MosaicToNewRaster(wc_tiles, gdb, "worldcover_raw", ...)
   arcpy.management.ProjectRaster("worldcover_raw", "worldcover_albers", SR_ALBERS, "NEAREST")
   # 注意土地覆盖用最近邻插值（NEAREST），不能用双线性（会混合类别编码）
   # 用 Con/Reclassify 提取各类别比例时在 Zonal Statistics 阶段完成

3. GEE 导出文件（env_vars_eastern_china_1km.tif）
   从 Google Drive 下载到 ENV_DIR 目录
   arcpy.management.ProjectRaster("env_vars_1km.tif", "env_vars_albers", SR_ALBERS, "BILINEAR")
   # 之后直接用 module4_step1_zonal.py 提取到网格

4. VIIRS 夜间灯光（若从 EOG 网站手动下载）
   注册 https://eogdata.mines.edu/ → 下载 VNL V2.2 年度合成
   选 average_masked 版本（已去除临时灯光和噪声）
   2019–2023 各下载一年 → 在 ArcGIS 中 Cell Statistics(MEAN) 取 5 年均值
"""


# ════════════════════════════════════════════════════════════════════════════════
# 主函数
# ════════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("=" * 60)
    print("环境数据获取脚本")
    print("=" * 60)
    print(f"输出目录: {ENV_DIR}")
    print(f"研究区范围: [{LON_MIN}°E–{LON_MAX}°E, {LAT_MIN}°N–{LAT_MAX}°N]")

    # ── Part A：免账号下载 ────────────────────────────────────────────────
    print("\n>>> 开始免账号下载（需要已安装 aws CLI）")
    print("    如未安装: https://aws.amazon.com/cli/")

    # 检查 aws CLI 是否可用
    r = subprocess.run([AWS_CMD, "--version"], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  ✗ aws CLI 未找到（路径: {AWS_CMD}），跳过 Part A")
        print("    安装后重新运行，或手动从以下地址下载：")
        print("    ESA WorldCover: https://worldcover2021.esa.int/downloader")
        print("    SRTM: https://dwtkns.com/srtm30m/")
    else:
        print(f"  ✓ aws CLI 可用: {r.stdout.strip()}")
        download_srtm()
        download_esa_worldcover()

    # ── Part B：GEE 导出 ──────────────────────────────────────────────────
    print("\n>>> 开始 GEE 导出")
    print("    请确认已完成: pip install earthengine-api && earthengine authenticate")
    GEE_PROJECT = input("  输入你的 GEE Project ID（按 Enter 跳过）: ").strip()
    if GEE_PROJECT:
        export_gee_vars(gee_project=GEE_PROJECT)
    else:
        print("  跳过 GEE 导出（可稍后单独调用 export_gee_vars()）")

    print("\n" + "=" * 60)
    print(POST_PROCESS_GUIDE)


