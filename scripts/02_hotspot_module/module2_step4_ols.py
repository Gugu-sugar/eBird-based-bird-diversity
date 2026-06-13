# module2_step4_ols.py — OLS 回归，获取去除观测努力后的多样性残差
# 因变量：H_shannon（Shannon 多样性）
# 控制变量：log_cl（清单数）+ log_duration（总时长，EBD 新增精确变量）
# 输出：grid_ols2（GDB），Residual 字段即 residual_H

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
GRID_FC    = os.path.join(GDB, "grid_15km")
OLS_OUT    = os.path.join(GDB, "grid_ols2")
REPORT     = os.path.join(WORKSPACE, "outputs", "reports", "ols2_report.pdf")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── 仅对满足门槛且 H_shannon 有效的网格做回归 ─────────────────────────────────
lyr = arcpy.management.MakeFeatureLayer(
    GRID_FC, "grid_lyr_ols2",
    where_clause = "cl_count >= 5 AND H_shannon IS NOT NULL AND log_cl IS NOT NULL"
)

cnt = int(arcpy.management.GetCount("grid_lyr_ols2")[0])
print(f"参与 OLS 的有效网格：{cnt:,} 个")

# ── OLS 回归 ──────────────────────────────────────────────────────────────────
# 控制变量说明：
#   log_cl       = log(cl_count+1)  — 清单数（EBD 精确值，比 Plan B 代理更准）
#   log_duration = log(total_duration_min+1) — 总观测时长（EBD 新增，更直接的努力度量）
# 两者合用可分离"观测次数多"与"每次观测时间长"两种努力度来源
arcpy.stats.OrdinaryLeastSquares(
    Input_Feature_Class    = "grid_lyr_ols2",
    Unique_ID_Field        = "FID_GRID",
    Output_Feature_Class   = OLS_OUT,
    Dependent_Variable     = "H_shannon",
    Explanatory_Variables  = "log_cl",
    Output_Report_File     = REPORT
)

print("✓ OLS 完成")
print(f"  残差字段 Residual = residual_H（正值 = 超出观测努力预期的多样性热点）")
print(f"  报告：{REPORT}")
print()
print("OLS 报告解读要点：")
print("  Adjusted R²   期望 0.1–0.4（Shannon H 对努力度不如物种数敏感，低 R² 仍有生态意义）")
print("  VIF(log_cl, log_duration)  若 > 7.5 → 删去 log_duration，仅保留 log_cl 重跑")
print("  Koenker(BP) p < 0.05 → 存在异方差，在汇报中声明")
print("  Jarque-Bera p < 0.05 → 残差非正态，检查极端值")


