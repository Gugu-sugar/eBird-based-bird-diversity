# module2_step5_morans.py — 检验 OLS 残差的空间自相关（Moran's I）
# 若 |z| > 1.96 → 残差存在空间自相关 → Gi* 阈值提高至 Gi_Bin ≥ 3

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
OLS_OUT    = os.path.join(GDB, "grid_ols2")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── Moran's I 空间自相关检验 ──────────────────────────────────────────────────
arcpy.stats.SpatialAutocorrelation(
    Input_Feature_Class                        = OLS_OUT,
    Input_Field                                = "Residual",
    Generate_Report                            = "GENERATE_REPORT",
    Conceptualization_of_Spatial_Relationships = "INVERSE_DISTANCE",
    Distance_Method                            = "EUCLIDEAN_DISTANCE",
    Standardization                            = "ROW",
    Distance_Band_or_Threshold_Distance        = 30000    # 30 km，与 Gi* 保持一致
)

print("✓ Moran's I 检验完成")
print()
print("结果解读：")
print("  |z-score| > 1.96 且 p < 0.05 → 残差存在显著空间自相关")
print("    → Step 6 Gi* 中将阈值提高至 Gi_Bin ≥ 3，以控制假阳性")
print("    → 模块 4 OLS 残差若同样显著，GWR 作为主模型")
print()
print("  |z-score| ≤ 1.96 → 残差空间随机，OLS 残差可靠")
print("    → Step 6 Gi* 保持默认阈值 Gi_Bin ≥ 2")
print()
print("请查看 ArcGIS Pro 结果面板中的 Moran's I 指数、z-score 和 p-value")


