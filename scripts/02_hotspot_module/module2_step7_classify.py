# module2_step7_classify.py — 四类网格分类（图 2 最终输出）
# 分类依据：cl_count（清单数门槛）、Residual（残差）、Gi_Bin（热点显著性）
# 新增类型"优势种主导区"（H 低、J 低，物种数不少但多样性低）
# 阈值：Gi_Bin ≥ 2（Moran's I 不显著）或 ≥ 3（Moran's I 显著），运行前手动设置

import arcpy
import numpy as np
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE  = r"C:\Users\25316\Desktop\空间分析\小项目"
GDB        = os.path.join(WORKSPACE, "outputs", "analysis.gdb")
HS_OUT     = os.path.join(GDB, "grid_hotspot2")

arcpy.env.workspace       = GDB
arcpy.env.overwriteOutput = True

# ── 热点阈值（根据 Moran's I 结果手动设置）───────────────────────────────────
# Moran's I 不显著 → GI_BIN_THRESHOLD = 2
# Moran's I 显著   → GI_BIN_THRESHOLD = 3
GI_BIN_THRESHOLD = 3   # Moran's I z=9.50, p<0.001 → 残差显著自相关，用 99% 置信阈值控制假阳性

# ── 补充 grid_hotspot2 缺失字段 ──────────────────────────────────────────────
# HotSpots 工具只携带了 Residual，需从上游表补回分类所需字段
OLS_OUT  = os.path.join(GDB, "grid_ols2")
GRID_FC  = os.path.join(GDB, "grid_15km")
hs_field_names = {f.name for f in arcpy.ListFields(HS_OUT)}

# SOURCE_ID（grid_hotspot2）→ OBJECTID（grid_ols2）：补 FID_GRID、H_shannon
if "FID_GRID" not in hs_field_names or "H_shannon" not in hs_field_names:
    arcpy.management.JoinField(HS_OUT, "SOURCE_ID", OLS_OUT, "OBJECTID",
                               ["FID_GRID", "H_shannon"])
    print("✓ 从 grid_ols2 补回 FID_GRID、H_shannon")

# FID_GRID（grid_hotspot2）→ FID_GRID（grid_15km）：补 cl_count、J_evenness
hs_field_names = {f.name for f in arcpy.ListFields(HS_OUT)}
if "cl_count" not in hs_field_names or "J_evenness" not in hs_field_names:
    arcpy.management.JoinField(HS_OUT, "FID_GRID", GRID_FC, "FID_GRID",
                               ["cl_count", "J_evenness"])
    print("✓ 从 grid_15km 补回 cl_count、J_evenness")

# ── 计算 H_shannon 中位数（用于判断"优势种主导区"）──────────────────────────
arr      = arcpy.da.TableToNumPyArray(HS_OUT, ["H_shannon"], skip_nulls=True)
H_median = float(np.median(arr["H_shannon"]))
print(f"H_shannon 中位数：{H_median:.3f}")
print(f"热点 Gi_Bin 阈值：≥ {GI_BIN_THRESHOLD}")

# ── 添加分类字段 ──────────────────────────────────────────────────────────────
if "grid_type" not in {f.name for f in arcpy.ListFields(HS_OUT)}:
    arcpy.management.AddField(HS_OUT, "grid_type", "TEXT", field_length=20)

# ── 逐行分类 ──────────────────────────────────────────────────────────────────
fields = ["cl_count", "Residual", "Gi_Bin", "H_shannon", "J_evenness", "grid_type"]
counts = {"真实生态热点": 0, "优势种主导区": 0, "冷点区": 0, "低观测可信度区": 0, "一般区域": 0}

with arcpy.da.UpdateCursor(HS_OUT, fields) as cur:
    for row in cur:
        cl, res, gi_bin, H, J, _ = row

        if cl is None or cl < 5:
            row[5] = "低观测可信度区"
        elif gi_bin is not None and gi_bin >= GI_BIN_THRESHOLD and res is not None and res > 0:
            row[5] = "真实生态热点"
        elif H is not None and H < H_median and J is not None and J < 0.6:
            # 物种数或许不少，但多样性低（少数物种主导）
            row[5] = "优势种主导区"
        elif gi_bin is not None and gi_bin <= -GI_BIN_THRESHOLD:
            row[5] = "冷点区"
        else:
            row[5] = "一般区域"

        counts[row[5]] = counts.get(row[5], 0) + 1
        cur.updateRow(row)

print(f"\n✓ 网格分类完成（H 中位数 = {H_median:.3f}）")
print()
print("分类结果：")
total = sum(counts.values())
for k, v in counts.items():
    pct = v / total * 100 if total > 0 else 0
    print(f"  {k:<12}：{v:5,} 格（{pct:.1f}%）")

print()
print("分类说明：")
print("  真实生态热点  — 控制观测努力后残差仍显著高值（Gi_Bin ≥ " + str(GI_BIN_THRESHOLD) + "）")
print("  优势种主导区  — H < 中位数且 J < 0.6，少数物种占主导")
print("  冷点区        — 多样性残差显著低值（Gi_Bin ≤ -" + str(GI_BIN_THRESHOLD) + "）")
print("  低观测可信度区— cl_count < 5，数据不足，需补充调查")
print("  一般区域      — 不满足以上任一条件")


