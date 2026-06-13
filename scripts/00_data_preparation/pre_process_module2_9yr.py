"""Preprocess 9-year eBird EBD inputs for Module 2 rerun.

Years: 2016-2019 + 2021-2025. Year 2020 is explicitly excluded.
Outputs are Module-2-specific files and do not replace the project-wide
`ebird_clean.csv` / `sampling_clean.csv`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


WORKSPACE = Path(r"C:\Users\25316\Desktop\空间分析\小项目")
RAW_INPUTS = [
    {
        "label": "2016_2020",
        "obs": WORKSPACE
        / "data"
        / "raw"
        / "ebd_2016_2020"
        / "ebd_CN_201601_202012_smp_relApr-2026.txt",
        "sampling": WORKSPACE
        / "data"
        / "raw"
        / "ebd_2016_2020"
        / "ebd_CN_201601_202012_smp_relApr-2026_sampling.txt",
    },
    {
        "label": "2021_2025",
        "obs": WORKSPACE
        / "data"
        / "raw"
        / "ebird_ebd"
        / "ebd_CN_202101_202512_smp_relApr-2026.txt",
        "sampling": WORKSPACE
        / "data"
        / "raw"
        / "ebird_ebd"
        / "ebd_CN_202101_202512_smp_relApr-2026_sampling.txt",
    },
]

OUT_SAMPLING = WORKSPACE / "data" / "interim" / "sampling_clean_m2_9yr.csv"
OUT_BIRDS = WORKSPACE / "data" / "interim" / "ebird_clean_m2_9yr.csv"

KEEP_YEARS = {2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025}
STUDY_STATE_CODES = {
    "CN-11",
    "CN-12",
    "CN-13",
    "CN-21",
    "CN-31",
    "CN-32",
    "CN-33",
    "CN-35",
    "CN-37",
    "CN-44",
}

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


def cl_group_from(group_id: pd.Series, cl_id: pd.Series) -> pd.Series:
    group = group_id.astype("string")
    return pd.Series(np.where(group.notna() & (group != ""), group, cl_id), index=group_id.index)


def read_sampling_one(item: dict[str, Path]) -> pd.DataFrame:
    print(f"\nSampling: {item['label']}")
    samp = pd.read_csv(
        item["sampling"],
        sep="\t",
        usecols=SAMP_COLS,
        low_memory=False,
        encoding="utf-8",
        dtype={"SAMPLING EVENT IDENTIFIER": "string", "GROUP IDENTIFIER": "string"},
    )
    print(f"  Raw rows: {len(samp):,}")
    samp = samp.rename(
        columns={
            "SAMPLING EVENT IDENTIFIER": "cl_id",
            "STATE CODE": "state_code",
            "LATITUDE": "latitude",
            "LONGITUDE": "longitude",
            "OBSERVATION DATE": "obs_date",
            "OBSERVER ID": "observer_id",
            "DURATION MINUTES": "duration_min",
            "EFFORT DISTANCE KM": "effort_km",
            "NUMBER OBSERVERS": "n_observers",
            "ALL SPECIES REPORTED": "complete_cl",
            "GROUP IDENTIFIER": "group_id",
        }
    )
    samp["obs_date"] = pd.to_datetime(samp["obs_date"], errors="coerce")
    samp["year"] = samp["obs_date"].dt.year
    samp["month"] = samp["obs_date"].dt.month
    keep = (
        (samp["complete_cl"] == 1)
        & samp["state_code"].isin(STUDY_STATE_CODES)
        & samp["year"].isin(KEEP_YEARS)
    )
    samp = samp.loc[keep].copy()
    samp["quarter"] = ((samp["month"] - 1) // 3 + 1).astype("Int64")
    samp["year_q"] = samp["year"].astype("Int64").astype(str) + "Q" + samp["quarter"].astype(str)
    samp["cl_group"] = cl_group_from(samp["group_id"], samp["cl_id"])
    before = len(samp)
    samp = samp.drop_duplicates(subset="cl_group").copy()
    print(f"  Kept after complete/study/year/group: {len(samp):,} ({before - len(samp):,} group duplicates)")
    return samp


def read_birds_one(item: dict[str, Path], valid_cl_ids: set[str]) -> pd.DataFrame:
    print(f"\nBird records: {item['label']}")
    chunks: list[pd.DataFrame] = []
    reader = pd.read_csv(
        item["obs"],
        sep="\t",
        usecols=OBS_COLS,
        low_memory=False,
        encoding="utf-8",
        chunksize=500_000,
        dtype={"SAMPLING EVENT IDENTIFIER": "string", "GROUP IDENTIFIER": "string"},
    )
    kept = 0
    for i, chunk in enumerate(reader, start=1):
        chunk["OBSERVATION DATE"] = pd.to_datetime(chunk["OBSERVATION DATE"], errors="coerce")
        year = chunk["OBSERVATION DATE"].dt.year
        keep = (
            (chunk["APPROVED"] == 1)
            & (chunk["ALL SPECIES REPORTED"] == 1)
            & chunk["STATE CODE"].isin(STUDY_STATE_CODES)
            & year.isin(KEEP_YEARS)
            & chunk["SAMPLING EVENT IDENTIFIER"].astype(str).isin(valid_cl_ids)
        )
        chunk = chunk.loc[keep].copy()
        if len(chunk):
            chunks.append(chunk)
            kept += len(chunk)
        print(f"  Chunk {i:3d}: cumulative kept {kept:,}", end="\r")
    print()

    if not chunks:
        return pd.DataFrame()

    df = pd.concat(chunks, ignore_index=True)
    df = df.rename(
        columns={
            "GLOBAL UNIQUE IDENTIFIER": "uid",
            "SCIENTIFIC NAME": "species",
            "STATE CODE": "state_code",
            "LATITUDE": "decimalLatitude",
            "LONGITUDE": "decimalLongitude",
            "OBSERVATION DATE": "eventDate",
            "OBSERVER ID": "recordedBy",
            "SAMPLING EVENT IDENTIFIER": "cl_id",
            "GROUP IDENTIFIER": "group_id",
        }
    )
    df = df.drop(columns=["APPROVED", "ALL SPECIES REPORTED"])
    df = df.dropna(subset=["decimalLatitude", "decimalLongitude", "species", "eventDate"])
    df = df[~df["species"].str.contains(r"\bsp\.\b|/", na=False, regex=True)].copy()
    df["year"] = df["eventDate"].dt.year
    df["month"] = df["eventDate"].dt.month
    df["day"] = df["eventDate"].dt.day
    df["quarter"] = ((df["month"] - 1) // 3 + 1).astype(int)
    df["year_q"] = df["year"].astype(str) + "Q" + df["quarter"].astype(str)
    df["cl_group"] = cl_group_from(df["group_id"], df["cl_id"])

    before = len(df)
    df = df.drop_duplicates(subset=["cl_group", "species"]).copy()
    print(f"  Deduplicated group/species: {before:,} -> {len(df):,}")
    return df


def main() -> None:
    OUT_SAMPLING.parent.mkdir(parents=True, exist_ok=True)

    print("=" * 72)
    print("Module 2 9-year preprocessing")
    print("Years kept:", ", ".join(map(str, sorted(KEEP_YEARS))))
    print("Year 2020 is excluded.")

    sampling_parts = [read_sampling_one(item) for item in RAW_INPUTS]
    sampling = pd.concat(sampling_parts, ignore_index=True)
    before = len(sampling)
    sampling = sampling.drop_duplicates(subset="cl_group").copy()
    print(f"\nCombined sampling: {before:,} -> {len(sampling):,} after cross-file group de-dup")
    print("Sampling by year:")
    print(sampling.groupby("year").size().to_string())
    sampling.to_csv(OUT_SAMPLING, index=False, encoding="utf-8-sig")
    print(f"Wrote: {OUT_SAMPLING}")

    valid_cl_ids = set(sampling["cl_id"].astype(str))
    bird_parts = [read_birds_one(item, valid_cl_ids) for item in RAW_INPUTS]
    birds = pd.concat([p for p in bird_parts if len(p)], ignore_index=True)
    before = len(birds)
    birds = birds.drop_duplicates(subset=["cl_group", "species"]).copy()
    print(f"\nCombined birds: {before:,} -> {len(birds):,} after cross-file group/species de-dup")
    print("Bird records by year:")
    print(birds.groupby("year").size().to_string())

    out_cols = [
        "uid",
        "species",
        "decimalLatitude",
        "decimalLongitude",
        "state_code",
        "eventDate",
        "year",
        "month",
        "day",
        "quarter",
        "year_q",
        "recordedBy",
        "cl_id",
        "cl_group",
    ]
    birds[out_cols].to_csv(OUT_BIRDS, index=False, encoding="utf-8-sig")
    print(f"Wrote: {OUT_BIRDS}")
    print("\nFinal summary:")
    print(f"  Sampling checklists: {len(sampling):,}")
    print(f"  Bird records:        {len(birds):,}")
    print(f"  Checklist groups:    {birds['cl_group'].nunique():,}")
    print(f"  Species:             {birds['species'].nunique():,}")


if __name__ == "__main__":
    main()
