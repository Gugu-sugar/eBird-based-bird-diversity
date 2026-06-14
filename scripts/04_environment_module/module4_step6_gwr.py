# module4_step6_gwr.py — 地理加权回归（GWR），捕获环境驱动的空间异质性
# 带宽方法：AICc 自动最优化（自适应核，应对观测密度不均）
# 输出：grid_gwr（GDB）+ 各变量局部系数栅格

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS_OUT     = os.path.join(WORKSPACE, "outputs", "module2_rerun",
                          "module2_12km_areaM_allyear_effort_cl5.gpkg")
GPKG_LAYER = os.path.join(HS_OUT, "module2_12km_areaM_allyear_effort_cl5")
GWR_OUT    = os.path.join(GDB, "grid_gwr")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── 与 OLS 相同的最终自变量（探索性回归 step3b 选定的最大 Adj R² 组合）────────
FINAL_VARS = "tidal_pct;coast_dist;wetland_pct;elev_mean;ntl_mean"

# ── 过滤有效网格 ──────────────────────────────────────────────────────────────
# 因变量 = residual（模块2 努力校正后多样性残差），与 OLS/热点定义一致
# 新变量在少数海岸边缘格为 NULL，需排除，保证与 OLS/ER 样本一致
lyr = arcpy.management.MakeFeatureLayer(
    GPKG_LAYER, "grid_lyr_gwr",
    where_clause = ("cl_count >= 5 AND residual IS NOT NULL "
                    "AND tidal_pct IS NOT NULL AND coast_dist IS NOT NULL "
                    "AND wetland_pct IS NOT NULL")
)
cnt = int(arcpy.management.GetCount("grid_lyr_gwr")[0])
print(f"参与 GWR 的有效网格：{cnt:,} 个")

# ── GWR ───────────────────────────────────────────────────────────────────────
arcpy.stats.GeographicallyWeightedRegression(
    in_features                  = "grid_lyr_gwr",
    dependent_field              = "residual",
    explanatory_field            = FINAL_VARS,
    out_featureclass             = GWR_OUT,
    kernel_type                  = "ADAPTIVE",   # 适应观测密度不均（东南密、西北稀）
    bandwidth_method             = "AICc",        # 自动最优带宽，避免过拟合
    distance                     = "",
    number_of_neighbors          = "",
    weight_field                 = "",
    coefficient_raster_workspace = GDB            # 导出各系数栅格到 GDB
)

print("✓ GWR 完成\n")

# ── 诊断指标提取（GWR 全局诊断写在 GP 消息中）────────────────────────────────
print("══════════════ GWR 诊断消息 ══════════════")
print(arcpy.GetMessages())
print("═══════════════════════════════════════════\n")

# ── 输出字段一览 + Local R² / 系数分布 ────────────────────────────────────────
fields = [f.name for f in arcpy.ListFields(GWR_OUT)]
print("grid_gwr 实际字段：", fields, "\n")

import numpy as np
import re
# 自动识别 LocalR2 与各系数字段
# GWR 系数字段命名为 C1_xxx, C2_xxx … （注意排除 StdErrCn_xxx 标准误字段）
lr2_field = next((f for f in fields if f.lower().replace("_", "") in ("localr2",)), None)
coef_fields = [f for f in fields if re.match(r"^C\d+_", f)]

def col_stats(fc, fld):
    arr = arcpy.da.TableToNumPyArray(fc, [fld], skip_nulls=True)[fld]
    return arr.min(), arr.max(), arr.mean(), np.median(arr)

if lr2_field:
    lo, hi, mu, md = col_stats(GWR_OUT, lr2_field)
    print(f"Local R² ({lr2_field}): min={lo:.3f}  max={hi:.3f}  mean={mu:.3f}  median={md:.3f}")

print("\n各变量局部系数分布（符号是否随空间翻转 → 空间非平稳性证据）：")
for cf in coef_fields:
    try:
        lo, hi, mu, md = col_stats(GWR_OUT, cf)
        flip = "符号翻转" if lo < 0 < hi else "符号一致"
        print(f"  {cf:<16} min={lo:+.4g}  max={hi:+.4g}  median={md:+.4g}  [{flip}]")
    except Exception as e:
        print(f"  {cf:<16} 读取失败: {e}")

# ── GWR 残差空间自相关检验（关键：GWR 是否真的吸收了 OLS 的残差自相关）────────
resid_field = next((f for f in fields if f.lower() in ("residual", "stdresid", "stdresidual")), None)
if resid_field:
    print(f"\n── GWR 残差 Moran's I 检验（字段 {resid_field}，30km）──")
    try:
        arcpy.stats.SpatialAutocorrelation(
            Input_Feature_Class                        = GWR_OUT,
            Input_Field                                = resid_field,
            Generate_Report                            = "GENERATE_REPORT",
            Conceptualization_of_Spatial_Relationships = "INVERSE_DISTANCE",
            Distance_Method                            = "EUCLIDEAN_DISTANCE",
            Standardization                            = "ROW",
            Distance_Band_or_Threshold_Distance        = 30000
        )
        # Moran's I / z / p 在 GP 消息中，直接打印消息更稳妥（getOutput 顺序易错位）
        print(arcpy.GetMessages())
        print("  解读：若 |z| 较 OLS（z=4.41）显著下降且 p>0.05，说明 GWR 已吸收空间自相关，模型设定合理；")
        print("        若仍显著，则 GWR 仍误设，需考虑空间回归（SEM/SLM）或补充变量。")
    except Exception as e:
        print(f"  Moran 检验失败: {e}")
else:
    print("\n⚠ 未找到 GWR 残差字段，请手动检查 grid_gwr 字段名后补做残差 Moran's I")

print()
print("可视化要点（图 4b）：")
print("  重点展示 Local R² 和最重要变量（RF step7 确定）的局部系数图")
print("  系数“符号翻转”的变量最值得做局部系数图：揭示驱动方向的地域差异")
