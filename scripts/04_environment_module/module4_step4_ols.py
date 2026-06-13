# module4_step4_ols.py — OLS 全局回归（模块 4，环境驱动分析）
# 因变量：freq_H（Shannon 多样性）
# 自变量：VIF 筛选后的环境变量（手动填写 FINAL_VARS）
# 输出：grid_ols4（GDB）+ ols4_report.pdf

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS_OUT     = os.path.join(WORKSPACE, "outputs", "module2_rerun",
                          "module2_20km_21_25_allyear_effort_cl5.gpkg")
GPKG_LAYER = os.path.join(HS_OUT, "module2_20km_21_25_allyear_effort_cl5")
OLS4_OUT   = os.path.join(GDB, "grid_ols4")
REPORT4    = os.path.join(WORKSPACE, "outputs", "reports", "ols4_report.pdf")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── 根据 VIF 结果填写最终自变量（用分号分隔）─────────────────────────────────
# VIF 结果：urban_pct（9.55）、ntl_mean（7.94）均超 7.5 阈值已剔除
FINAL_VARS = "ndvi_mean;water_pct;ndvi_cv;elev_mean;wetland_pct"

# ── 过滤有效网格 ──────────────────────────────────────────────────────────────
lyr = arcpy.management.MakeFeatureLayer(
    GPKG_LAYER, "grid_lyr4",
    where_clause = "cl_count >= 5 AND freq_H IS NOT NULL"
)
cnt = int(arcpy.management.GetCount("grid_lyr4")[0])
print(f"参与 OLS 的有效网格：{cnt:,} 个")
print(f"因变量：freq_H")
print(f"自变量：{FINAL_VARS}")

# ── OLS 回归 ──────────────────────────────────────────────────────────────────
arcpy.stats.OrdinaryLeastSquares(
    Input_Feature_Class    = "grid_lyr4",
    Unique_ID_Field        = "FID_GRID",
    Output_Feature_Class   = OLS4_OUT,
    Dependent_Variable     = "freq_H",
    Explanatory_Variables  = FINAL_VARS,
    Output_Report_File     = REPORT4
)

print(f"\n✓ OLS（模块 4）完成")
print(f"  报告：{REPORT4}")
print()
print("关键检验项：")
print("  VIF（各自变量）  全部 ≤ 7.5 → 模型可信")
print("  Adjusted R²     期望 0.3–0.6（环境变量对多样性的解释力）")
print("  Koenker(BP) p   < 0.05 → 异方差，建议 GWR 作主模型")
print("  Jarque-Bera p   < 0.05 → 残差非正态，汇报中声明")
print()
print("下一步：运行 module4_step5_morans.py 检验 OLS 残差空间自相关")
