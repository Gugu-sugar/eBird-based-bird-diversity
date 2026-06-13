# module4_step2_ndvi_cv.py — 计算 NDVI 变异系数（ndvi_cv）并导出属性表
# ndvi_cv = ndvi_std / ndvi_mean，反映植被季节性（生境异质性代理）
# 输出：grid_analysis.csv（供 VIF 检验和随机森林使用）

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE    = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB          = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS_OUT       = os.path.join(WORKSPACE, "outputs", "module2_rerun",
                            "module2_20km_21_25_allyear_effort_cl5.gpkg")
# ArcPy 字段操作需要带图层名的完整路径
GPKG_LAYER   = os.path.join(HS_OUT, "module2_20km_21_25_allyear_effort_cl5")
ANALYSIS_CSV = os.path.join(WORKSPACE, "data", "interim", "grid_analysis.csv")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── 添加并计算 ndvi_cv ────────────────────────────────────────────────────────
if "ndvi_cv" not in {f.name for f in arcpy.ListFields(GPKG_LAYER)}:
    arcpy.management.AddField(GPKG_LAYER, "ndvi_cv", "DOUBLE")

arcpy.management.CalculateField(
    GPKG_LAYER, "ndvi_cv",
    "(!ndvi_std! / !ndvi_mean!) if (!ndvi_mean! and !ndvi_mean! > 0) else None",
    "PYTHON3"
)
print("✓ ndvi_cv 计算完成（ndvi_std / ndvi_mean）")

# ── 导出属性表为 CSV ──────────────────────────────────────────────────────────
arcpy.conversion.TableToTable(
    in_rows         = GPKG_LAYER,
    out_path        = os.path.dirname(ANALYSIS_CSV),
    out_name        = "grid_analysis.csv"
)
print(f"✓ 属性表导出：{ANALYSIS_CSV}")
print()
print("grid_analysis.csv 包含字段：")
print("  因变量：freq_H（主）、species_richness、J_evenness、chao2")
print("  控制变量：cl_count、log_cl、log_duration、log_obs")
print("  自变量候选：ndvi_mean、ndvi_cv、water_pct、elev_mean、")
print("              ntl_mean、wetland_pct、urban_pct")
print("  分类标签：grid_type、Gi_Bin")
print()
print("下一步：运行 module4_step3_vif.py 检验多重共线性")
