# module2_step4_ols_quad.py — OLS（含二次项）验证版
# 目的：检验上海冷点是否为 log 线性模型在高观测端饱和失配造成的假象
# 模型：H_shannon ~ log_cl_c + log_cl_sq
#   log_cl_c  = log_cl - mean(log_cl)   （中心化线性项）
#   log_cl_sq = log_cl_c²               （中心化二次项，捕捉饱和曲率，避免与线性项共线）
# 残差不受中心化影响；中心化仅用于压低 VIF 通过诊断
# 输出：覆盖 grid_ols2，供 step5/6/7 复用

import arcpy
import os
import numpy as np

WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
GRID_FC    = os.path.join(GDB, "grid_15km")
OLS_OUT    = os.path.join(GDB, "grid_ols2")
REPORT     = os.path.join(WORKSPACE, "outputs", "reports", "ols2_quad_report.pdf")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

WHERE = "cl_count >= 5 AND H_shannon IS NOT NULL AND log_cl IS NOT NULL"

# ── 1) 计算参与回归子集的 log_cl 均值（用于中心化）─────────────────────────────
arr = arcpy.da.TableToNumPyArray(
    arcpy.management.MakeFeatureLayer(GRID_FC, "lyr_mean", where_clause=WHERE),
    ["log_cl"], skip_nulls=True)
mean_logcl = float(np.mean(arr["log_cl"]))
print(f"参与回归网格的 log_cl 均值（中心化基准）：{mean_logcl:.4f}")

# ── 2) 添加并计算中心化线性项 + 中心化二次项 ─────────────────────────────────
for fld in ("log_cl_c", "log_cl_sq"):
    if fld not in {f.name for f in arcpy.ListFields(GRID_FC)}:
        arcpy.management.AddField(GRID_FC, fld, "DOUBLE")

with arcpy.da.UpdateCursor(GRID_FC, ["log_cl", "log_cl_c", "log_cl_sq"]) as cur:
    for row in cur:
        if row[0] is None:
            row[1] = None; row[2] = None
        else:
            c = row[0] - mean_logcl
            row[1] = c
            row[2] = c * c
        cur.updateRow(row)
print("✓ 已计算 log_cl_c（中心化）、log_cl_sq（中心化平方）")

# ── 3) 选取有效网格 ───────────────────────────────────────────────────────────
arcpy.management.MakeFeatureLayer(GRID_FC, "grid_lyr_quad", where_clause=WHERE)
cnt = int(arcpy.management.GetCount("grid_lyr_quad")[0])
print(f"参与 OLS 的有效网格：{cnt:,} 个")

# ── 4) OLS（二次项）─────────────────────────────────────────────────────────────
arcpy.stats.OrdinaryLeastSquares(
    Input_Feature_Class    = "grid_lyr_quad",
    Unique_ID_Field        = "FID_GRID",
    Output_Feature_Class   = OLS_OUT,
    Dependent_Variable     = "H_shannon",
    Explanatory_Variables  = "log_cl_c;log_cl_sq",
    Output_Report_File     = REPORT
)

print("✓ OLS（含二次项）完成 → 覆盖 grid_ols2")
print(f"  报告：{REPORT}")
print()
print("对比检验点：")
print("  二次项 log_cl_sq 系数应显著为负（饱和：努力越高边际多样性越低）")
print("  Adjusted R² 应高于线性模型的 0.295（曲率被解释）")
print("  VIF 应 < 7.5（中心化后线性项与二次项近正交）")
