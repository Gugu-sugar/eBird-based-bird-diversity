# module2_step1_grid.py — 生成 15 km 分析网格
# 依赖：ArcGIS Pro（ArcPy）
# study_area.shp 已到位（data/boundaries/），EPSG:4490，市级沿海城市面，覆盖 10 省市（含闽粤沿海）
# 注意：必须先把研究区投影到目标坐标系再取范围，否则地理坐标（度）被误读为米，只生成 1 格

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
STUDY_SHP  = os.path.join(WORKSPACE, "data", "boundaries", "study_area.shp")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True
# Asia Albers Equal Area Conic（ESRI:102025）：
#   中央经线 105°E，标准纬线 15°N/65°N，适合覆盖 110-125°E 的多省区研究区
#   面积等积投影，生态分析首选（4528 zone 38 只覆盖 111-117°E，范围不足）
SR_ALBERS = arcpy.SpatialReference(102025)

# ── 创建 GDB（若不存在）──────────────────────────────────────────────────────
if not arcpy.Exists(GDB):
    arcpy.management.CreateFileGDB(os.path.join(WORKSPACE, "outputs"), "analysis.gdb")
    print("✓ 创建 analysis.gdb")

# ── 确定 Extent（先投影到目标坐标系，单位统一为米）──────────────────────────
STUDY_PROJ = os.path.join(GDB, "study_area_proj_tmp")

if arcpy.Exists(STUDY_SHP):
    arcpy.management.Project(STUDY_SHP, STUDY_PROJ, SR_ALBERS)
    desc   = arcpy.Describe(STUDY_PROJ)
    extent = desc.extent
    print(f"✓ 使用研究区边界：{STUDY_SHP}")
    print(f"  投影后范围（米）：X [{extent.XMin/1e6:.3f}M, {extent.XMax/1e6:.3f}M]  "
          f"Y [{extent.YMin/1e6:.3f}M, {extent.YMax/1e6:.3f}M]")
else:
    # Asia Albers 下东部沿海近似包络（预跑用），待边界到位后重跑
    extent = arcpy.Extent(1200000, 2000000, 3200000, 5500000)
    STUDY_PROJ = None
    print("⚠ 研究区 shapefile 未找到，使用默认包络范围预跑")

# ── 生成 15 km × 15 km 正方形网格 ────────────────────────────────────────────
GRID_RAW = os.path.join(GDB, "grid_15km_raw")
arcpy.management.GenerateTessellation(
    Output_Feature_Class = GRID_RAW,
    Extent               = extent,
    Shape_Type           = "SQUARE",
    Size                 = "225000000 SquareMeters",   # 15000 × 15000 m
    Spatial_Reference    = SR_ALBERS
)
raw_cnt = int(arcpy.management.GetCount(GRID_RAW)[0])
print(f"✓ 粗网格生成完成（{raw_cnt:,} 格，裁剪前）")

# ── 裁剪至研究区 ──────────────────────────────────────────────────────────────
GRID_FC = os.path.join(GDB, "grid_15km")
if arcpy.Exists(STUDY_SHP) and STUDY_PROJ:
    arcpy.analysis.Clip(
        in_features      = GRID_RAW,
        clip_features    = STUDY_PROJ,
        out_feature_class= GRID_FC
    )
    arcpy.management.Delete(GRID_RAW)
    arcpy.management.Delete(STUDY_PROJ)
    print(f"✓ 已按研究区边界裁剪 → grid_15km")
else:
    arcpy.management.Rename(GRID_RAW, GRID_FC)

# ── 添加 FID_GRID 字段（后续 Join 的关联键）─────────────────────────────────
if "FID_GRID" not in [f.name for f in arcpy.ListFields(GRID_FC)]:
    arcpy.management.AddField(GRID_FC, "FID_GRID", "LONG")
    arcpy.management.CalculateField(GRID_FC, "FID_GRID", "!OBJECTID!", "PYTHON3")
    print("✓ 添加 FID_GRID 字段")

cnt = int(arcpy.management.GetCount(GRID_FC)[0])
print(f"✓ 网格要素数：{cnt:,} 个 15 km × 15 km 格")
print(f"  输出：{GRID_FC}")


