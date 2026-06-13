# module2_step6_hotspot.py — Getis-Ord Gi* 热点分析
# 输入：grid_ols2（OLS 残差 Residual = residual_H）
# 距离带：30 km（2 倍网格边长），启用 FDR 校正
# 若 Moran's I 显著，手动将 GI_BIN 阈值调整为 ≥ 3

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
OLS_OUT    = os.path.join(GDB, "grid_ols2")
HS_OUT     = os.path.join(GDB, "grid_hotspot2")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── Gi* 热点分析 ──────────────────────────────────────────────────────────────
arcpy.stats.HotSpots(
    Input_Feature_Class                        = OLS_OUT,
    Input_Field                                = "Residual",
    Output_Feature_Class                       = HS_OUT,
    Conceptualization_of_Spatial_Relationships = "FIXED_DISTANCE_BAND",
    Distance_Method                            = "EUCLIDEAN_DISTANCE",
    Standardization                            = "ROW",
    Distance_Band_or_Threshold_Distance        = 30000,    # 30 km
    Self_Potential_Field                       = "",
    Weights_Matrix_File                        = "",
    Apply_False_Discovery_Rate__FDR__Correction = "APPLY_FDR"
)

print("✓ Gi* 热点分析完成")
print(f"  输出：{HS_OUT}")
print()
print("输出字段说明：")
print("  GiZScore   — 标准化 z 分数")
print("  GiPValue   — p 值（已 FDR 校正）")
print("  Gi_Bin     —  3: 99% 置信热点")
print("               2: 95% 置信热点")
print("               1: 90% 置信热点")
print("               0: 不显著")
print("              -1/-2/-3: 冷点")
print()
print("热点阈值参考：")
print("  Moran's I 不显著 → Gi_Bin ≥ 2 视为热点（95% 置信）")
print("  Moran's I 显著   → Gi_Bin ≥ 3 视为热点（99% 置信，控制假阳性）")


