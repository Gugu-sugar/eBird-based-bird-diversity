# module4_step5_morans.py — 检验 OLS4 残差空间自相关
# |z| > 1.96 → 残差显著自相关 → GWR 为主模型（step6）；否则 OLS 结论可靠

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
OLS4_OUT   = os.path.join(GDB, "grid_ols4")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── Moran's I 检验 OLS4 残差 ──────────────────────────────────────────────────
arcpy.stats.SpatialAutocorrelation(
    Input_Feature_Class                        = OLS4_OUT,
    Input_Field                                = "StdResid",
    Generate_Report                            = "GENERATE_REPORT",
    Conceptualization_of_Spatial_Relationships = "INVERSE_DISTANCE",
    Distance_Method                            = "EUCLIDEAN_DISTANCE",
    Standardization                            = "ROW",
    Distance_Band_or_Threshold_Distance        = 30000
)

print("✓ Moran's I（OLS4 残差）检验完成")
print()
print("决策树：")
print("  |z| > 1.96，p < 0.05 → 空间自相关显著")
print("    → GWR 作为主模型（step6）")
print("    → 在汇报中说明 OLS 标准误被低估，变量显著性仅作参考")
print()
print("  |z| ≤ 1.96 → 空间自相关不显著，OLS 结论可靠")
print("    → GWR 作扩展验证（探索空间异质性）")
print()
print("注：物种多样性数据几乎必然存在空间自相关，GWR 通常更合适。")
print("    如 GWR Local_R² 空间变异大，说明环境驱动存在明显地域差异。")


