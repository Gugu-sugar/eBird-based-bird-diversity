# module2_step3_fields.py — 将统计结果 Join 回网格并计算 OLS 控制变量
# 输入：grid_stats.csv → grid_15km（GDB）
# 新增字段：log_cl（log 清单数）、log_duration（log 总时长）、log_obs

import arcpy
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
STATS_CSV  = os.path.join(WORKSPACE, "data", "interim", "grid_stats.csv")
GRID_FC    = os.path.join(GDB, "grid_15km")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── Join 多样性统计字段到网格 ─────────────────────────────────────────────────
join_fields = [
    "obs_count", "species_richness", "cl_count",
    "H_shannon", "J_evenness", "chao2",
    "month_count", "observer_count", "low_obs",
    "total_duration_min", "mean_effort_km", "mean_n_observers",
]

arcpy.management.JoinField(
    in_data    = GRID_FC,
    in_field   = "FID_GRID",
    join_table = STATS_CSV,
    join_field = "FID_GRID",
    fields     = join_fields
)
print("✓ 多样性统计字段 Join 完成")

# ── 添加 OLS 控制变量（对数变换）─────────────────────────────────────────────
new_fields = {
    "log_cl":       "math.log(!cl_count! + 1) if !cl_count! else None",
    "log_obs":      "math.log(!obs_count! + 1) if !obs_count! else None",
    "log_duration": "math.log(!total_duration_min! + 1) if !total_duration_min! else None",
}

existing = {f.name for f in arcpy.ListFields(GRID_FC)}
for fname, expr in new_fields.items():
    if fname not in existing:
        arcpy.management.AddField(GRID_FC, fname, "DOUBLE")
    arcpy.management.CalculateField(GRID_FC, fname, expr, "PYTHON3", "import math")
    print(f"  ✓ {fname} 计算完成")

# ── 字段说明 ──────────────────────────────────────────────────────────────────
print("\n字段说明：")
print("  H_shannon       - 主因变量（Shannon 多样性，基于清单发现率）")
print("  species_richness- 辅助指标（物种数 S）")
print("  J_evenness      - 辅助指标（Pielou 均匀度）")
print("  chao2           - 辅助指标（Chao2 估计真实物种数）")
print("  log_cl          - OLS 控制变量（精确清单数的对数，EBD Plan A）")
print("  log_duration    - OLS 控制变量（总观测时长的对数，来自 EBD sampling 文件）")
print("  log_obs         - OLS 控制变量（观测记录数的对数）")
print("\n✓ 所有字段计算完成")


