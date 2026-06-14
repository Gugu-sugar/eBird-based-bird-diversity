# module4_step7_rf.py — 随机森林变量重要性排序（ArcGIS Forest-based Regression）
# 仅用于变量重要性排序，不用于预测（ArcPy RF 无空间交叉验证，精度高估）
# 输出：rf_importance.png（图 4c）

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS_OUT     = os.path.join(WORKSPACE, "outputs", "module2_rerun",
                          "module2_12km_areaM_allyear_effort_cl5.gpkg")
GPKG_LAYER = os.path.join(HS_OUT, "module2_12km_areaM_allyear_effort_cl5")
RF_OUT     = os.path.join(GDB, "grid_rf")
IMP_TBL    = os.path.join(GDB, "rf_importance")
IMP_PNG    = os.path.join(WORKSPACE, "outputs", "figures", "rf_importance.png")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True
arcpy.CheckOutExtension("Spatial")

# 最终自变量：探索性回归 step3b 选定的最大 Adj R² 组合（与 OLS/GWR 一致）
FINAL_VARS = "tidal_pct;coast_dist;wetland_pct;elev_mean;ntl_mean"

# ── 过滤有效网格（新变量海岸边缘格 NULL 需排除，保证与 OLS/GWR/ER 样本一致）──
lyr = arcpy.management.MakeFeatureLayer(
    GPKG_LAYER, "grid_lyr_rf",
    where_clause = ("cl_count >= 5 AND residual IS NOT NULL "
                    "AND tidal_pct IS NOT NULL AND coast_dist IS NOT NULL "
                    "AND wetland_pct IS NOT NULL")
)
cnt = int(arcpy.management.GetCount("grid_lyr_rf")[0])
print(f"参与随机森林的有效网格：{cnt:,} 个")

# ── 随机森林（仅训练，不预测）────────────────────────────────────────────────
# 因变量 = residual（模块2 努力校正后多样性残差，与 OLS/GWR/热点定义一致）
# percentage_for_training：ArcGIS Forest 中此参数实为“留作验证的百分比”，
#   有效范围 0–50。取 30 = 留 30% 作验证集 → 70% 训练 / 30% 验证。
arcpy.stats.Forest(
    prediction_type         = "TRAIN",
    in_features             = "grid_lyr_rf",
    variable_predict        = "residual",
    explanatory_variables   = FINAL_VARS,
    output_features         = RF_OUT,
    output_importance_table = IMP_TBL,
    number_of_trees         = 500,
    minimum_leaf_size       = 5,
    sample_size             = 100,
    percentage_for_training = 30,
    output_trained_model    = os.path.join(GDB, "rf_model")
)
print("✓ 随机森林训练完成")

# ── 可视化变量重要性 ──────────────────────────────────────────────────────────
try:
    import pandas as pd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    imp_arr = arcpy.da.TableToNumPyArray(IMP_TBL, ["VARIABLES", "IMPORTANCE", "PERCENTAGE"])
    df_imp  = pd.DataFrame(imp_arr).sort_values("IMPORTANCE", ascending=True)

    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.barh(df_imp["VARIABLES"], df_imp["PERCENTAGE"], color="#2196F3")
    ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=9)
    ax.set_xlabel("Variable Importance (%)", fontsize=11)
    ax.set_title("Random Forest Variable Importance\n(Dependent: Effort-corrected Diversity Residual)", fontsize=12)
    ax.set_xlim(0, df_imp["PERCENTAGE"].max() * 1.25)
    plt.tight_layout()
    plt.savefig(IMP_PNG, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"✓ 变量重要性图输出：{IMP_PNG}")

    print("\n变量重要性排序：")
    for _, row in df_imp.sort_values("PERCENTAGE", ascending=False).iterrows():
        print(f"  {row['VARIABLES']:<15} {row['PERCENTAGE']:.1f}%")

except ImportError:
    print("  matplotlib/pandas 未安装，跳过可视化；请在 ArcGIS Pro Notebook 中手动绘图")

print()
print("⚠ 注意：ArcPy RF 默认 k-fold CV 不适用于空间数据（训练/测试集空间相邻导致精度高估）")
print("  本步骤结果仅用于变量重要性排序，不用于报告预测精度（OOB R²）")
