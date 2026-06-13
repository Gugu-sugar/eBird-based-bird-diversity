# pre_process.py — EBD 原生格式预处理（Plan A，使用 SAMPLING EVENT IDENTIFIER）
# 数据：eBird Basic Dataset relApr-2026，中国 2021-01 至 2025-12（smp 版）
# 输出：ebird_clean.csv（观测记录）+ sampling_clean.csv（checklist 努力度）

import pandas as pd
import numpy as np
import os

# ── 路径配置 ──────────────────────────────────────────────────────────────────
WORKSPACE    = r"C:\Users\25316\Desktop\空间分析\小项目"
EBD_DIR      = os.path.join(WORKSPACE, "data", "raw", "ebird_ebd")
EBD_OBS      = os.path.join(EBD_DIR, "ebd_CN_202101_202512_smp_relApr-2026.txt")
EBD_SAMPLING = os.path.join(EBD_DIR, "ebd_CN_202101_202512_smp_relApr-2026_sampling.txt")
CLEAN_CSV    = os.path.join(WORKSPACE, "data", "interim", "ebird_clean.csv")
SAMPLING_CSV = os.path.join(WORKSPACE, "data", "interim", "sampling_clean.csv")

# ── 研究区省份代码（东部沿海；后续 ArcGIS Clip 精确裁剪）─────────────────────
STUDY_STATE_CODES = {
    "CN-11",   # 北京
    "CN-12",   # 天津
    "CN-13",   # 河北
    "CN-21",   # 辽宁
    "CN-31",   # 上海
    "CN-32",   # 江苏
    "CN-33",   # 浙江
    "CN-35",   # 福建（沿海城市）
    "CN-37",   # 山东
    "CN-44",   # 广东（沿海城市）
}


# ════════════════════════════════════════════════════════════════════════════
# Step 1：处理采样事件表（sampling 文件，checklist 级别）
# ════════════════════════════════════════════════════════════════════════════
print("=" * 60)
print("Step 1: 读取采样事件表（sampling 文件）…")

SAMP_COLS = [
    "SAMPLING EVENT IDENTIFIER",
    "STATE CODE",
    "LATITUDE",
    "LONGITUDE",
    "OBSERVATION DATE",
    "OBSERVER ID",
    "DURATION MINUTES",
    "EFFORT DISTANCE KM",
    "NUMBER OBSERVERS",
    "ALL SPECIES REPORTED",
    "GROUP IDENTIFIER",
]

samp = pd.read_csv(
    EBD_SAMPLING,
    sep       = "\t",
    usecols   = SAMP_COLS,
    low_memory= False,
    encoding  = "utf-8",
)

samp = samp.rename(columns={
    "SAMPLING EVENT IDENTIFIER": "cl_id",
    "STATE CODE":                "state_code",
    "LATITUDE":                  "latitude",
    "LONGITUDE":                 "longitude",
    "OBSERVATION DATE":          "obs_date",
    "OBSERVER ID":               "observer_id",
    "DURATION MINUTES":          "duration_min",
    "EFFORT DISTANCE KM":        "effort_km",
    "NUMBER OBSERVERS":          "n_observers",
    "ALL SPECIES REPORTED":      "complete_cl",
    "GROUP IDENTIFIER":          "group_id",
})

print(f"  原始 sampling 行数：{len(samp):,}")

# 仅保留完整清单（complete checklist）
samp = samp[samp["complete_cl"] == 1].copy()
print(f"  完整清单过滤后：   {len(samp):,}")

# 研究区过滤
samp = samp[samp["state_code"].isin(STUDY_STATE_CODES)].copy()
print(f"  东部沿海省份过滤后：{len(samp):,}")

# 日期解析与时间字段
samp["obs_date"] = pd.to_datetime(samp["obs_date"])
samp["year"]     = samp["obs_date"].dt.year
samp["month"]    = samp["obs_date"].dt.month
samp["quarter"]  = ((samp["month"] - 1) // 3 + 1).astype(int)
samp["year_q"]   = samp["year"].astype(str) + "Q" + samp["quarter"].astype(str)

# GROUP 去重：联合观测提交独立 checklist 时共享 GROUP IDENTIFIER
# 同一 GROUP 只保留第一条，避免将联合观测重复计为多份 checklist
samp["cl_group"] = np.where(
    samp["group_id"].notna() & (samp["group_id"] != ""),
    samp["group_id"],
    samp["cl_id"]
)
samp_dedup = samp.drop_duplicates(subset="cl_group").copy()

print(f"  GROUP 去重后有效 checklist：{len(samp_dedup):,}")
print(f"  时间范围：{samp_dedup['year'].min()}—{samp_dedup['year'].max()}")

samp_dedup.to_csv(SAMPLING_CSV, index=False, encoding="utf-8-sig")
print(f"  ✓ 采样表输出：{SAMPLING_CSV}")

# 有效 cl_id 集合（用于过滤主文件，确保一致性）
valid_cl_ids = set(samp["cl_id"])


# ════════════════════════════════════════════════════════════════════════════
# Step 2：读取主观测文件（446 万行，分块读取节省内存）
# ════════════════════════════════════════════════════════════════════════════
print("\nStep 2: 读取主观测文件（~1.57 GB，分块处理…）")

OBS_COLS = [
    "GLOBAL UNIQUE IDENTIFIER",
    "SCIENTIFIC NAME",
    "STATE CODE",
    "LATITUDE",
    "LONGITUDE",
    "OBSERVATION DATE",
    "OBSERVER ID",
    "SAMPLING EVENT IDENTIFIER",
    "ALL SPECIES REPORTED",
    "GROUP IDENTIFIER",
    "APPROVED",
]

chunks = []
CHUNK = 500_000

reader = pd.read_csv(
    EBD_OBS,
    sep       = "\t",
    usecols   = OBS_COLS,
    low_memory= False,
    encoding  = "utf-8",
    chunksize = CHUNK,
)

for i, chunk in enumerate(reader):
    # 审核通过 + 完整清单 + 研究区 + 与 sampling 表一致
    chunk = chunk[chunk["APPROVED"] == 1]
    chunk = chunk[chunk["ALL SPECIES REPORTED"] == 1]
    chunk = chunk[chunk["STATE CODE"].isin(STUDY_STATE_CODES)]
    chunk = chunk[chunk["SAMPLING EVENT IDENTIFIER"].isin(valid_cl_ids)]
    if len(chunk):
        chunks.append(chunk)
    kept = sum(len(c) for c in chunks)
    print(f"  块 {i+1:3d} 处理完，累计保留 {kept:,} 条", end="\r")

print()
df = pd.concat(chunks, ignore_index=True)
print(f"  主文件读取完成，保留 {len(df):,} 条观测记录")


# ════════════════════════════════════════════════════════════════════════════
# Step 3：字段整理与清洗
# ════════════════════════════════════════════════════════════════════════════
print("\nStep 3: 字段整理与清洗…")

df = df.rename(columns={
    "GLOBAL UNIQUE IDENTIFIER":  "uid",
    "SCIENTIFIC NAME":           "species",
    "STATE CODE":                "state_code",
    "LATITUDE":                  "decimalLatitude",
    "LONGITUDE":                 "decimalLongitude",
    "OBSERVATION DATE":          "eventDate",
    "OBSERVER ID":               "recordedBy",
    "SAMPLING EVENT IDENTIFIER": "cl_id",
    "GROUP IDENTIFIER":          "group_id",
})

df = df.drop(columns=["APPROVED", "ALL SPECIES REPORTED"])

# 丢弃缺坐标或缺物种名的记录
df = df.dropna(subset=["decimalLatitude", "decimalLongitude", "species"])

# 排除属级或不确定记录（含 "sp." 或 "/" 的名称）
df = df[~df["species"].str.contains(r"\bsp\.\b|/", na=False, regex=True)]

# 日期解析
df["eventDate"] = pd.to_datetime(df["eventDate"])
df["year"]      = df["eventDate"].dt.year
df["month"]     = df["eventDate"].dt.month
df["day"]       = df["eventDate"].dt.day
df["quarter"]   = ((df["month"] - 1) // 3 + 1).astype(int)
df["year_q"]    = df["year"].astype(str) + "Q" + df["quarter"].astype(str)

# GROUP 去重：同一 GROUP + 同一物种只保留一条（避免联合观测重复计物种）
df["cl_group"] = np.where(
    df["group_id"].notna() & (df["group_id"] != ""),
    df["group_id"],
    df["cl_id"]
)
before = len(df)
df = df.drop_duplicates(subset=["cl_group", "species"]).copy()
print(f"  GROUP 物种去重：{before:,} → {len(df):,} 条（去除 {before - len(df):,} 条重复）")


# ════════════════════════════════════════════════════════════════════════════
# Step 4：输出
# ════════════════════════════════════════════════════════════════════════════
print("\nStep 4: 写出 ebird_clean.csv…")

OUT_COLS = [
    "uid", "species", "decimalLatitude", "decimalLongitude",
    "state_code", "eventDate", "year", "month", "day",
    "quarter", "year_q", "recordedBy", "cl_id", "cl_group",
]

df[OUT_COLS].to_csv(CLEAN_CSV, index=False, encoding="utf-8-sig")

print("\n" + "=" * 60)
print(f"清洗后观测记录数：{len(df):,}")
print(f"有效 checklist 数：{df['cl_id'].nunique():,}")
print(f"  （含 GROUP 去重后有效单元：{df['cl_group'].nunique():,}）")
print(f"唯一物种数：      {df['species'].nunique():,}")
print(f"时间范围：        {df['year'].min()}—{df['year'].max()}")
print(f"\n省份分布（观测记录数）：")
print(df.groupby("state_code")["uid"].count().sort_values(ascending=False).to_string())
print(f"\n✓ 观测表 → {CLEAN_CSV}")
print(f"✓ 采样表 → {SAMPLING_CSV}")


