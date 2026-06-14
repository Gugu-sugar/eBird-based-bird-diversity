# module4_step3b_exploratory.py — 探索性回归（Exploratory Regression）
# ============================================================================
# 定位：用 ArcGIS 探索性回归从 11 个候选变量中客观搜索最佳 OLS 组合，
#       取代 v1 的手工 VIF 逐步剔除来确定 FINAL_VARS。
#
# 与 step3(VIF) 的关系：不重复。VIF 只查共线性；ER 穷举变量子集，对每个候选
# 模型同时检查 调整R² / 各系数 p / maxVIF / Jarque-Bera正态 / 残差Moran's I，
# 只保留通过全部阈值的模型。VIF 是 ER 内部的一个子检查。
#
# 因变量 = residual（模块2 努力校正后多样性残差，与 OLS/GWR/RF/热点定义一致）。
# 输出：通过/未通过模型清单 + 各诊断，写入报告供 step4 选定 FINAL_VARS。

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS_OUT     = os.path.join(WORKSPACE, "outputs", "module2_rerun",
                          "module2_12km_areaM_allyear_effort_cl5.gpkg")
GPKG_LAYER = os.path.join(HS_OUT, "module2_12km_areaM_allyear_effort_cl5")
REPORT     = os.path.join(WORKSPACE, "outputs", "reports", "exploratory_regression.txt")
RESULT_TBL = os.path.join(GDB, "er_results")

os.makedirs(os.path.dirname(REPORT), exist_ok=True)
arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── 候选自变量（v1 的 7 个 + v2 第二批 4 个）──────────────────────────────────
CANDIDATES = ("ndvi_mean;ndvi_cv;water_pct;elev_mean;ntl_mean;wetland_pct;"
              "urban_pct;tidal_pct;coast_dist;lc_shannon;pa_pct")

# ── 过滤有效网格（与 OLS/GWR/RF 完全一致的样本）──────────────────────────────
# 所有候选变量非空 → 与 VIF(393) 样本一致；ArcGIS 回归不接受解释变量含 NULL
_nn = " AND ".join(f"{v} IS NOT NULL" for v in CANDIDATES.split(";"))
WHERE = f"cl_count >= 5 AND residual IS NOT NULL AND {_nn}"
lyr = arcpy.management.MakeFeatureLayer(GPKG_LAYER, "grid_lyr_er", where_clause=WHERE)
cnt = int(arcpy.management.GetCount("grid_lyr_er")[0])
print(f"参与探索性回归的有效网格：{cnt:,} 个")
print(f"因变量：residual")
print(f"候选变量（{len(CANDIDATES.split(';'))} 个）：{CANDIDATES}")

# ── 探索性回归 ────────────────────────────────────────────────────────────────
# 阈值说明：
#   Min Adj R²        0.1   —— v1 全模型仅 0.05，设 0.1 现实地判断“是否有组合显著改善”
#   Max coef p        0.05  —— 系数显著性
#   Max VIF           7.5   —— 与 step3 一致
#   Min Jarque-Bera p 0.1   —— 残差正态
#   Min SAC p         0.1   —— 残差无显著空间自相关（关键：环境模型能否消除盈余的空间结构）
arcpy.stats.ExploratoryRegression(
    Input_Features                                = "grid_lyr_er",
    Dependent_Variable                            = "residual",
    Candidate_Explanatory_Variables               = CANDIDATES,
    Weights_Matrix_File                           = None,
    Output_Report_File                            = REPORT,
    Output_Results_Table                          = RESULT_TBL,
    Maximum_Number_of_Explanatory_Variables       = 5,
    Minimum_Number_of_Explanatory_Variables       = 1,
    Minimum_Acceptable_Adj_R_Squared              = 0.1,
    Maximum_Coefficient_p_value_Cutoff            = 0.05,
    Maximum_VIF_Value_Cutoff                      = 7.5,
    Minimum_Acceptable_Jarque_Bera_p_value        = 0.1,
    Minimum_Acceptable_Spatial_Autocorrelation_p_value = 0.1
)

print("\n✓ 探索性回归完成")
print(arcpy.GetMessages())
print(f"\n报告：{REPORT}")
print("解读要点：")
print("  · 看 'Passing Models'：若为空 → 没有任何候选组合能同时通过全部诊断，")
print("    这本身是强结论（宽尺度环境变量无法解释努力校正盈余的空间结构）。")
print("  · 看 'Highest Adjusted R-Squared Results'：最优组合的 Adj R² 上限。")
print("  · 看各变量在通过模型中的出现频率与系数符号一致性 → 选定 step4 的 FINAL_VARS。")
