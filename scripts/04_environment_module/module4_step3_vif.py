# module4_step3_vif.py — 多重共线性检验（VIF），确定最终自变量集
# VIF > 7.5 的变量逐步剔除；输出可直接粘贴到 step4/step6/step7 的 FINAL_VARS

import pandas as pd
import numpy as np
from statsmodels.stats.outliers_influence import variance_inflation_factor
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE    = r"C:\Users\25316\Desktop\空间分析\小项目"
ANALYSIS_CSV = os.path.join(WORKSPACE, "data", "interim", "grid_analysis.csv")

df = pd.read_csv(ANALYSIS_CSV)

# ── 候选自变量 ────────────────────────────────────────────────────────────────
# v1 的 7 个 + v2 第二批 4 个（潮滩/距岸线/地类香农/保护地）
CAND_VARS = ["ndvi_mean", "ndvi_cv", "water_pct", "elev_mean",
             "ntl_mean",  "wetland_pct", "urban_pct",
             "tidal_pct", "coast_dist", "lc_shannon", "pa_pct"]

# VIF 必须在与回归（OLS/GWR/RF）完全相同的样本上计算：
#   cl_count >= 5（与模块2主图一致）+ 因变量 residual 非空 + 所有候选变量非空
# 因变量已改为 residual（模块2 freq_H~log_cl_c+log_cl_sq 的努力校正残差），
# 与模块2热点定义保持一致。
df_clean = df[df["cl_count"] >= 5].dropna(subset=["residual"] + CAND_VARS)
print(f"有效网格数（cl_count>=5 + residual + 所有候选变量均非空）：{len(df_clean):,}")

X = df_clean[CAND_VARS].astype(float)

# ── 相关矩阵（辅助判断共线性方向）────────────────────────────────────────────
print("\n── 相关矩阵 ─────────────────────────────────────────────")
print(X.corr().round(2).to_string())

# ── VIF 计算 ─────────────────────────────────────────────────────────────────
print("\n── VIF 结果 ─────────────────────────────────────────────")
vif_df = pd.DataFrame({
    "Variable": CAND_VARS,
    "VIF":      [variance_inflation_factor(X.values, i) for i in range(X.shape[1])]
}).sort_values("VIF", ascending=False)

print(vif_df.to_string(index=False))
print("\n⚠ VIF > 7.5 的变量需从 OLS/GWR/RF 模型中剔除")

# ── 自动筛选（VIF ≤ 7.5）─────────────────────────────────────────────────────
final_vars = vif_df[vif_df["VIF"] <= 7.5]["Variable"].tolist()
arcgis_str = ";".join(final_vars)

print("\n── 建议自变量集 ─────────────────────────────────────────")
print(f"Python list : {final_vars}")
print(f"ArcGIS 格式 : \"{arcgis_str}\"")
print()
print("请将 ArcGIS 格式字符串粘贴到：")
print("  module4_step4_ols.py  → FINAL_VARS")
print("  module4_step6_gwr.py  → FINAL_VARS")
print("  module4_step7_rf.py   → FINAL_VARS")
print()
print("预期剔除候选（常见共线对）：")
print("  urban_pct  ↔ ntl_mean      （城镇用地 & 夜间灯光高度相关）")
print("  ndvi_std   已转为 ndvi_cv，不再单独进入模型")


