# module4_step7_rf.py — 随机森林变量重要性排序（ArcGIS Forest-based Regression）
# 仅用于变量重要性排序，不用于预测（ArcPy RF 无空间交叉验证，精度高估）
# 输出：rf_importance.png（图 4c）

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS_OUT     = os.path.join(WORKSPACE, "outputs", "module2_rerun",
                          "module2_20km_21_25_allyear_effort_cl5.gpkg")
GPKG_LAYER = os.path.join(HS_OUT, "module2_20km_21_25_allyear_effort_cl5")
RF_OUT     = os.path.join(GDB, "grid_rf")
IMP_TBL    = os.path.join(GDB, "rf_importance")
IMP_PNG    = os.path.join(WORKSPACE, "outputs", "figures", "rf_importance.png")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True
arcpy.CheckOutExtension("Spatial")

# VIF 筛选后最终自变量：urban_pct（9.55）、ntl_mean（7.94）已剔除
FINAL_VARS = "ndvi_mean;water_pct;ndvi_cv;elev_mean;wetland_pct"

# ── 过滤有效网格 ──────────────────────────────────────────────────────────────
lyr = arcpy.management.MakeFeatureLayer(
    GPKG_LAYER, "grid_lyr_rf",
    where_clause = "cl_count >= 5 AND freq_H IS NOT NULL"
)
cnt = int(arcpy.management.GetCount("grid_lyr_rf")[0])
print(f"参与随机森林的有效网格：{cnt:,} 个")

# ── 随机森林（仅训练，不预测）────────────────────────────────────────────────
arcpy.stats.Forest(
    prediction_type                 = "TRAIN_ONLY",
    in_features                     = "grid_lyr_rf",
    variable_predict                = "freq_H",
    treat_variable_as_categorical    = "",
    explanatory_variables           = FINAL_VARS,
    features_to_predict             = "",
    output_features                 = RF_OUT,
    explanatory_variable_importance = IMP_TBL,
    number_of_trees                 = 500,
    minimum_leaf_size               = 5,
    max_depth                       = 0,
    sample_size                     = 100,
    random_variables                = 0,       # 0 = sqrt(n_features)，默认
    percentage_for_training         = 30,
    output_trained_model            = os.path.join(GDB, "rf_model")
)
print("✓ 随机森林训练完成")

# ── 可视化变量重要性 ──────────────────────────────────────────────────────────
try:
    import pandas as pd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    imp_arr = arcpy.da.TableToNumPyArray(IMP_TBL, ["Variable", "Importance"])
    df_imp  = pd.DataFrame(imp_arr).sort_values("Importance", ascending=True)

    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.barh(df_imp["Variable"], df_imp["Importance"], color="#2196F3")
    ax.bar_label(bars, fmt="%.3f", padding=3, fontsize=9)
    ax.set_xlabel("变量重要性（归一化）", fontsize=11)
    ax.set_title("随机森林变量重要性排序\n（因变量：Shannon 多样性 H）", fontsize=12)
    ax.set_xlim(0, df_imp["Importance"].max() * 1.2)
    plt.tight_layout()
    plt.savefig(IMP_PNG, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"✓ 变量重要性图输出：{IMP_PNG}")

    print("\n变量重要性排序：")
    for _, row in df_imp.sort_values("Importance", ascending=False).iterrows():
        print(f"  {row['Variable']:<15} {row['Importance']:.4f}")

except ImportError:
    print("  matplotlib/pandas 未安装，跳过可视化；请在 ArcGIS Pro Notebook 中手动绘图")

print()
print("⚠ 注意：ArcPy RF 默认 k-fold CV 不适用于空间数据（训练/测试集空间相邻导致精度高估）")
print("  本步骤结果仅用于变量重要性排序，不用于报告预测精度（OOB R²）")
