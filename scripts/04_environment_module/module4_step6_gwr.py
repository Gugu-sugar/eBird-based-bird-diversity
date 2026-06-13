# module4_step6_gwr.py — 地理加权回归（GWR），捕获环境驱动的空间异质性
# 带宽方法：AICc 自动最优化（自适应核，应对观测密度不均）
# 输出：grid_gwr（GDB）+ 各变量局部系数栅格

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS_OUT     = os.path.join(WORKSPACE, "outputs", "module2_rerun",
                          "module2_20km_21_25_allyear_effort_cl5.gpkg")
GPKG_LAYER = os.path.join(HS_OUT, "module2_20km_21_25_allyear_effort_cl5")
GWR_OUT    = os.path.join(GDB, "grid_gwr")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── 与 OLS 相同的最终自变量（VIF 筛选：urban_pct/ntl_mean 已剔除）────────────
FINAL_VARS = "ndvi_mean;water_pct;ndvi_cv;elev_mean;wetland_pct"

# ── 过滤有效网格 ──────────────────────────────────────────────────────────────
lyr = arcpy.management.MakeFeatureLayer(
    GPKG_LAYER, "grid_lyr_gwr",
    where_clause = "cl_count >= 5 AND freq_H IS NOT NULL"
)
cnt = int(arcpy.management.GetCount("grid_lyr_gwr")[0])
print(f"参与 GWR 的有效网格：{cnt:,} 个")

# ── GWR ───────────────────────────────────────────────────────────────────────
arcpy.stats.GeographicallyWeightedRegression(
    in_features                  = "grid_lyr_gwr",
    dependent_field              = "freq_H",
    explanatory_field            = FINAL_VARS,
    out_featureclass             = GWR_OUT,
    kernel_type                  = "ADAPTIVE",   # 适应观测密度不均（东南密、西北稀）
    bandwidth_method             = "AICc",        # 自动最优带宽，避免过拟合
    distance                     = "",
    number_of_neighbors          = "",
    weight_field                 = "",
    coefficient_raster_workspace = GDB            # 导出各系数栅格到 GDB
)

print("✓ GWR 完成")
print()
print("输出字段（grid_gwr）：")
print("  Local_R2          — 局部拟合优度（渐变色图：蓝低→红高）")
print("  C_ndvi_mean       — NDVI 局部回归系数（正=促进多样性，负=抑制）")
print("  C_water_pct       — 水体比例局部系数")
print("  C_elev_mean       — 海拔局部系数")
print("  C_wetland_pct     — 湿地比例局部系数")
print("  C_ndvi_cv         — NDVI 季节性局部系数")
print("  Residual          — GWR 残差")
print()
print("可视化要点（图 4b）：")
print("  重点展示 Local_R2 和最重要变量（RF step7 确定）的局部系数图")
print("  C_water_pct/C_wetland_pct 红色区 = 湿地-水体生境多样性驱动热区")
