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
                          "module2_12km_areaM_allyear_effort_cl5.gpkg")
GPKG_LAYER = os.path.join(HS_OUT, "module2_12km_areaM_allyear_effort_cl5")
OLS4_OUT   = os.path.join(GDB, "grid_ols4")
REPORT4    = os.path.join(WORKSPACE, "outputs", "reports", "ols4_report.pdf")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── 最终自变量：探索性回归(step3b)选定的最大 Adj R² 组合 ──────────────────────
# ER 结果：该组合 AdjR²=0.198（v1 仅 0.05）、maxVIF=2.11，全部系数显著。
# 3 个第二批新变量（tidal_pct/coast_dist/pa_pct）全部入选，潮滩+保护地为最强正向驱动。
FINAL_VARS = "tidal_pct;coast_dist;wetland_pct;elev_mean;ntl_mean"

# ── 过滤有效网格（新变量在少数海岸边缘格为 NULL，需排除，保证与 ER 样本一致）──
lyr = arcpy.management.MakeFeatureLayer(
    GPKG_LAYER, "grid_lyr4",
    where_clause = ("cl_count >= 5 AND residual IS NOT NULL "
                    "AND tidal_pct IS NOT NULL AND coast_dist IS NOT NULL "
                    "AND wetland_pct IS NOT NULL")
)
cnt = int(arcpy.management.GetCount("grid_lyr4")[0])
print(f"参与 OLS 的有效网格：{cnt:,} 个")
print(f"因变量：residual（模块2 努力校正后多样性残差，与热点定义一致）")
print(f"自变量：{FINAL_VARS}")

# ── OLS 回归 ──────────────────────────────────────────────────────────────────
# 因变量 = residual：模块2 freq_H ~ log_cl_c + log_cl_sq 的 OLS 残差。
# 该残差与观测努力正交（corr≈0），直接消除努力混淆；且正是模块2 Gi* 热点
# 所聚集的量，模块4 在解释“同一张热点图”的环境驱动，逻辑完全自洽。
arcpy.stats.OrdinaryLeastSquares(
    Input_Feature_Class    = "grid_lyr4",
    Unique_ID_Field        = "FID_GRID",
    Output_Feature_Class   = OLS4_OUT,
    Dependent_Variable     = "residual",
    Explanatory_Variables  = FINAL_VARS,
    Output_Report_File     = REPORT4
)

print(f"\n✓ OLS（模块 4）完成")
print(f"  报告：{REPORT4}")
print()
print("关键检验项：")
print("  VIF（各自变量）  全部 ≤ 7.5 → 模型可信")
print("  Adjusted R²     环境变量对【努力校正后】多样性残差的解释力")
print("  Koenker(BP) p   < 0.05 → 异方差，建议 GWR 作主模型")
print("  Jarque-Bera p   < 0.05 → 残差非正态，汇报中声明")
print()
print("下一步：运行 module4_step5_morans.py 检验 OLS 残差空间自相关")
