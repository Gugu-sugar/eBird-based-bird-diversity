"""Module 2 rerun: spring migration + effort filter + scale sensitivity.

This script intentionally writes new outputs and does not overwrite the
existing ArcPy 15 km results. It uses GeoPandas/StatsModels/SciPy so the rerun
can proceed even when ArcPy is unavailable in the current shell.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import sparse
from scipy.spatial import cKDTree
from scipy.stats import norm
from shapely.geometry import box
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.outliers_influence import variance_inflation_factor


WORKSPACE = Path(r"C:\Users\25316\Desktop\空间分析\小项目")
STUDY_SHP = Path(
    os.environ.get(
        "M2_STUDY_SHP",
        str(WORKSPACE / "data" / "boundaries" / "study_area.shp"),
    )
)
EBIRD_CSV = Path(
    os.environ.get(
        "M2_EBIRD_CSV",
        str(WORKSPACE / "data" / "interim" / "ebird_clean.csv"),
    )
)
SAMPLING_CSV = Path(
    os.environ.get(
        "M2_SAMPLING_CSV",
        str(WORKSPACE / "data" / "interim" / "sampling_clean.csv"),
    )
)
INTERIM_DIR = WORKSPACE / "data" / "interim"
PROCESSED_DIR = WORKSPACE / "data" / "processed"
OUT_DIR = WORKSPACE / "outputs" / "module2_rerun"

CRS_ANALYSIS = "ESRI:102025"
MONTHS = (4, 5)
DURATION_RANGE = (5, 300)
MAX_DISTANCE_KM = 5
MAX_OBSERVERS = 10
GI_BIN_THRESHOLD = 3
PERMUTATIONS = 999
RANDOM_SEED = 42
DIVERSITY_FIELD = "freq_H"


def parse_int_list(env_name: str, default: str) -> tuple[int, ...]:
    raw = os.environ.get(env_name, default)
    return tuple(int(part.strip()) for part in raw.split(",") if part.strip())


def parse_months(env_name: str, default: str) -> tuple[int, ...] | None:
    raw = os.environ.get(env_name, default).strip().lower()
    if raw in {"all", "*", ""}:
        return None
    return tuple(int(part.strip()) for part in raw.split(",") if part.strip())


def parse_bool(env_name: str, default: str) -> bool:
    raw = os.environ.get(env_name, default).strip().lower()
    return raw in {"1", "true", "yes", "y", "on"}


KEEP_YEARS = parse_int_list("M2_YEARS", "2021,2022,2023,2024,2025")
KEEP_MONTHS = parse_months("M2_MONTHS", "4,5")
FILTER_EFFORT = parse_bool("M2_FILTER_EFFORT", "1")
GRID_SIZES_KM = parse_int_list("M2_GRID_SIZES_KM", "20,25")
MIN_CL_VALUES = parse_int_list("M2_MIN_CL_VALUES", "5,10")
TAG = os.environ.get("M2_TAG", "spring45_effort")


@dataclass
class RunResult:
    grid_km: int
    min_cl: int
    total_cells: int
    valid_cells: int
    hotspot_cells: int
    coldspot_cells: int
    general_cells: int
    moran_i: float
    moran_z: float
    moran_p: float
    adj_r2: float
    quad_coef: float
    quad_p_robust: float
    output_gpkg: Path
    stats_csv: Path


def ensure_dirs() -> None:
    for path in (INTERIM_DIR, PROCESSED_DIR, OUT_DIR):
        path.mkdir(parents=True, exist_ok=True)


def read_and_filter_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    print("Reading sampling data...")
    print(f"  Input sampling: {SAMPLING_CSV}")
    print(f"  Input birds:    {EBIRD_CSV}")
    print(f"  Years kept:     {', '.join(map(str, KEEP_YEARS))}")
    print(
        "  Months kept:    "
        + ("all" if KEEP_MONTHS is None else ", ".join(map(str, KEEP_MONTHS)))
    )
    print(f"  Effort filter:  {'on' if FILTER_EFFORT else 'off'}")
    print(f"  Output tag:     {TAG}")
    sampling = pd.read_csv(
        SAMPLING_CSV,
        dtype={"cl_id": "string", "cl_group": "string"},
        low_memory=False,
    )
    sampling["cl_group"] = sampling["cl_group"].fillna(sampling["cl_id"])

    if FILTER_EFFORT:
        duration_ok = sampling["duration_min"].between(
            DURATION_RANGE[0], DURATION_RANGE[1], inclusive="both"
        )
        distance_ok = sampling["effort_km"].isna() | (sampling["effort_km"] <= MAX_DISTANCE_KM)
        observers_ok = sampling["n_observers"].isna() | (sampling["n_observers"] <= MAX_OBSERVERS)
    else:
        duration_ok = pd.Series(True, index=sampling.index)
        distance_ok = pd.Series(True, index=sampling.index)
        observers_ok = pd.Series(True, index=sampling.index)
    year_ok = sampling["year"].isin(KEEP_YEARS)
    month_ok = pd.Series(True, index=sampling.index) if KEEP_MONTHS is None else sampling["month"].isin(KEEP_MONTHS)
    keep = duration_ok & distance_ok & observers_ok & year_ok & month_ok

    sampling_f = sampling.loc[keep].copy()
    print(
        f"  Sampling checklists kept: {len(sampling_f):,} / {len(sampling):,} "
        f"({len(sampling_f) / len(sampling) * 100:.2f}%)"
    )

    print("Reading bird records...")
    bird_cols = [
        "species",
        "decimalLatitude",
        "decimalLongitude",
        "year",
        "month",
        "recordedBy",
        "cl_id",
        "cl_group",
    ]
    birds = pd.read_csv(
        EBIRD_CSV,
        usecols=bird_cols,
        dtype={"cl_id": "string", "cl_group": "string"},
        low_memory=False,
    )
    birds["cl_group"] = birds["cl_group"].fillna(birds["cl_id"])

    valid_cl_ids = set(sampling_f["cl_id"].dropna().astype(str))
    valid_groups = set(sampling_f["cl_group"].dropna().astype(str))
    birds_f = birds.loc[
        birds["cl_id"].astype(str).isin(valid_cl_ids)
        | birds["cl_group"].astype(str).isin(valid_groups)
    ].copy()

    # Keep only the target season as an extra guard in case cl_id/group joins
    # retained records from another month.
    bird_month_ok = (
        pd.Series(True, index=birds_f.index)
        if KEEP_MONTHS is None
        else birds_f["month"].isin(KEEP_MONTHS)
    )
    birds_f = birds_f.loc[birds_f["year"].isin(KEEP_YEARS) & bird_month_ok].copy()

    sampling_out = INTERIM_DIR / f"sampling_clean_m2_{TAG}.csv"
    birds_out = INTERIM_DIR / f"ebird_clean_m2_{TAG}.csv"
    sampling_f.to_csv(sampling_out, index=False)
    birds_f.to_csv(birds_out, index=False)

    print(
        f"  Bird records kept: {len(birds_f):,} / {len(birds):,}; "
        f"species={birds_f['species'].nunique():,}; "
        f"groups={birds_f['cl_group'].nunique():,}"
    )
    print(f"  Wrote filtered sampling: {sampling_out}")
    print(f"  Wrote filtered birds:    {birds_out}")
    return sampling_f, birds_f


def dissolved_study_area() -> gpd.GeoDataFrame:
    study = gpd.read_file(STUDY_SHP).to_crs(CRS_ANALYSIS)
    return gpd.GeoDataFrame(geometry=[study.geometry.union_all()], crs=study.crs)


def build_grid(study_one: gpd.GeoDataFrame, grid_km: int) -> gpd.GeoDataFrame:
    size = grid_km * 1000
    geom = study_one.geometry.iloc[0]
    minx, miny, maxx, maxy = geom.bounds

    cells = []
    for x in np.arange(math.floor(minx / size) * size, maxx + size, size):
        for y in np.arange(math.floor(miny / size) * size, maxy + size, size):
            cell = box(x, y, x + size, y + size)
            if cell.intersects(geom):
                clipped = cell.intersection(geom)
                if not clipped.is_empty:
                    cells.append(clipped)

    grid = gpd.GeoDataFrame({"FID_GRID": np.arange(1, len(cells) + 1)}, geometry=cells, crs=study_one.crs)
    grid["grid_km"] = grid_km
    print(f"  Built {grid_km} km grid: {len(grid):,} cells")
    return grid


def point_join(df: pd.DataFrame, x_col: str, y_col: str, grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    gdf = gpd.GeoDataFrame(
        df.copy(),
        geometry=gpd.points_from_xy(df[x_col], df[y_col]),
        crs="EPSG:4326",
    ).to_crs(grid.crs)
    return gpd.sjoin(gdf, grid[["FID_GRID", "geometry"]], how="inner", predicate="within")


def chao2_estimate(freq: pd.Series, n_cl: int, n_sp: int) -> float:
    q1 = int((freq == 1).sum())
    q2 = int((freq == 2).sum())
    if n_cl <= 1:
        return float(n_sp)
    if q2 > 0:
        return float(n_sp + (n_cl - 1) / n_cl * (q1**2) / (2 * q2))
    return float(n_sp + (n_cl - 1) / n_cl * q1 * (q1 - 1) / 2.0)


def diversity_metrics_for_grid(fid: int, sub: pd.DataFrame, effort_by_grid: pd.DataFrame) -> dict[str, float]:
    effort = effort_by_grid.loc[fid] if fid in effort_by_grid.index else None
    n_cl_effort = int(effort["cl_count"]) if effort is not None else 0

    cl_sp = sub.drop_duplicates(subset=["cl_group", "species"])
    n_sp = int(cl_sp["species"].nunique())
    n_cl_with_species = int(cl_sp["cl_group"].nunique())
    n_cl = max(n_cl_effort, n_cl_with_species)

    out: dict[str, float] = {
        "FID_GRID": fid,
        "obs_count": int(len(sub)),
        "species_richness": n_sp,
        "cl_count": n_cl,
        "checklists_with_species": n_cl_with_species,
        "observer_count": int(sub["recordedBy"].nunique()),
        "freq_H": np.nan,
        "freq_evenness": np.nan,
        "shannon_H_norm": np.nan,
        "hill_q1": np.nan,
        "hill_q2": np.nan,
        "chao2": np.nan,
    }

    if n_cl < 2 or n_sp < 2:
        return out

    freq = cl_sp.groupby("species")["cl_group"].nunique().astype(float)
    pi = freq / n_cl
    freq_h = float(-np.sum(pi * np.log(pi + 1e-15)))
    rel = freq / freq.sum()
    shannon_norm = float(-np.sum(rel * np.log(rel + 1e-15)))
    hill_q1 = float(np.exp(shannon_norm))
    hill_q2 = float(1.0 / np.sum(rel**2))

    out.update(
        {
            "freq_H": freq_h,
            "freq_evenness": float(freq_h / np.log(n_sp)) if n_sp > 1 else np.nan,
            "shannon_H_norm": shannon_norm,
            "hill_q1": hill_q1,
            "hill_q2": hill_q2,
            "chao2": chao2_estimate(freq, n_cl, n_sp),
        }
    )
    return out


def calculate_grid_stats(
    grid: gpd.GeoDataFrame, sampling_f: pd.DataFrame, birds_f: pd.DataFrame, grid_km: int
) -> gpd.GeoDataFrame:
    print(f"Spatial joining sampling to {grid_km} km grid...")
    samp_joined = point_join(sampling_f, "longitude", "latitude", grid)
    effort = (
        samp_joined.groupby("FID_GRID")
        .agg(
            cl_count=("cl_group", "nunique"),
            total_duration_min=("duration_min", "sum"),
            mean_effort_km=("effort_km", "mean"),
            mean_n_observers=("n_observers", "mean"),
        )
        .astype({"cl_count": int})
    )

    print(f"  Sampling records inside study grid: {len(samp_joined):,}")
    print(f"  Cells with checklists: {(effort['cl_count'] > 0).sum():,}")

    print(f"Spatial joining bird records to {grid_km} km grid...")
    bird_joined = point_join(birds_f, "decimalLongitude", "decimalLatitude", grid)
    print(f"  Bird records inside study grid: {len(bird_joined):,}")

    rows = []
    for fid, sub in bird_joined.groupby("FID_GRID"):
        rows.append(diversity_metrics_for_grid(int(fid), sub, effort))
    stats = pd.DataFrame(rows)

    if stats.empty:
        stats = pd.DataFrame({"FID_GRID": grid["FID_GRID"]})

    stats = grid[["FID_GRID", "geometry", "grid_km"]].merge(stats, on="FID_GRID", how="left")
    effort_reset = effort.reset_index()
    effort_cols = ["FID_GRID", "total_duration_min", "mean_effort_km", "mean_n_observers"]
    stats = stats.merge(effort_reset[effort_cols], on="FID_GRID", how="left")

    # Prefer sampling-derived cl_count for grids with effort but no valid species
    stats = stats.merge(effort_reset[["FID_GRID", "cl_count"]], on="FID_GRID", how="left", suffixes=("", "_effort"))
    stats["cl_count"] = stats["cl_count_effort"].combine_first(stats["cl_count"]).fillna(0).astype(int)
    stats = stats.drop(columns=["cl_count_effort"])

    for col in ("obs_count", "species_richness", "checklists_with_species", "observer_count"):
        if col in stats.columns:
            stats[col] = stats[col].fillna(0).astype(int)
    stats["low_obs_5"] = (stats["cl_count"] < 5).astype(int)
    stats["low_obs_10"] = (stats["cl_count"] < 10).astype(int)

    gstats = gpd.GeoDataFrame(stats, geometry="geometry", crs=grid.crs)
    csv_path = INTERIM_DIR / f"grid_stats_{grid_km}km_{TAG}.csv"
    gstats.drop(columns="geometry").to_csv(csv_path, index=False)
    print(f"  Wrote stats CSV: {csv_path}")
    print(
        f"  Valid cells: cl>=5 {(gstats['cl_count'] >= 5).sum():,}; "
        f"cl>=10 {(gstats['cl_count'] >= 10).sum():,}"
    )
    return gstats


def fit_quad_ols(gdf: gpd.GeoDataFrame, min_cl: int) -> tuple[gpd.GeoDataFrame, dict[str, float]]:
    work = gdf.copy()
    work["log_cl"] = np.where(work["cl_count"] > 0, np.log(work["cl_count"] + 1), np.nan)

    valid = work[(work["cl_count"] >= min_cl) & work[DIVERSITY_FIELD].notna() & work["log_cl"].notna()].copy()
    mean_log = float(valid["log_cl"].mean())
    valid["log_cl_c"] = valid["log_cl"] - mean_log
    valid["log_cl_sq"] = valid["log_cl_c"] ** 2

    x = sm.add_constant(valid[["log_cl_c", "log_cl_sq"]])
    y = valid[DIVERSITY_FIELD].astype(float)
    model = sm.OLS(y, x).fit()
    robust = model.get_robustcov_results(cov_type="HC3")

    valid["predicted"] = model.predict(x)
    valid["residual"] = model.resid
    valid["std_residual"] = model.get_influence().resid_studentized_internal

    vif = {
        "vif_log_cl_c": float(variance_inflation_factor(x.values, 1)),
        "vif_log_cl_sq": float(variance_inflation_factor(x.values, 2)),
    }

    metrics = {
        "n_valid": int(len(valid)),
        "mean_log_cl": mean_log,
        "adj_r2": float(model.rsquared_adj),
        "coef_const": float(model.params["const"]),
        "coef_log_cl_c": float(model.params["log_cl_c"]),
        "coef_log_cl_sq": float(model.params["log_cl_sq"]),
        "robust_p_log_cl_c": float(robust.pvalues[1]),
        "robust_p_log_cl_sq": float(robust.pvalues[2]),
        **vif,
    }

    result_cols = [
        "FID_GRID",
        "log_cl",
        "log_cl_c",
        "log_cl_sq",
        "predicted",
        "residual",
        "std_residual",
    ]
    work = work.merge(valid[result_cols], on="FID_GRID", how="left")
    return work, metrics


def neighbor_matrix(gdf_valid: gpd.GeoDataFrame, distance_m: float, include_self: bool) -> sparse.csr_matrix:
    centroids = gdf_valid.geometry.centroid
    coords = np.column_stack([centroids.x.to_numpy(), centroids.y.to_numpy()])
    tree = cKDTree(coords)
    neigh = tree.query_ball_tree(tree, distance_m)
    rows, cols = [], []
    for i, items in enumerate(neigh):
        for j in items:
            if include_self or i != j:
                rows.append(i)
                cols.append(j)
    data = np.ones(len(rows), dtype=float)
    n = len(gdf_valid)
    return sparse.csr_matrix((data, (rows, cols)), shape=(n, n))


def morans_i(gdf: gpd.GeoDataFrame, distance_m: float) -> dict[str, float]:
    valid = gdf[gdf["residual"].notna()].copy()
    x = valid["residual"].to_numpy(dtype=float)
    z = x - x.mean()
    n = len(z)
    w = neighbor_matrix(valid, distance_m, include_self=False)
    s0 = float(w.sum())
    denom = float(np.sum(z**2))
    obs = float(n / s0 * (z @ (w @ z)) / denom) if s0 and denom else np.nan

    rng = np.random.default_rng(RANDOM_SEED)
    perms = np.empty(PERMUTATIONS, dtype=float)
    for k in range(PERMUTATIONS):
        zp = rng.permutation(z)
        perms[k] = n / s0 * (zp @ (w @ zp)) / np.sum(zp**2)
    p = float((np.sum(np.abs(perms) >= abs(obs)) + 1) / (PERMUTATIONS + 1))
    z_score = float((obs - perms.mean()) / perms.std(ddof=1))
    return {"moran_i": obs, "moran_z": z_score, "moran_p": p}


def gi_star(gdf: gpd.GeoDataFrame, distance_m: float) -> gpd.GeoDataFrame:
    out = gdf.copy()
    valid = out[out["residual"].notna()].copy()
    x = valid["residual"].to_numpy(dtype=float)
    n = len(x)
    w = neighbor_matrix(valid, distance_m, include_self=True)

    xbar = float(x.mean())
    s = float(np.sqrt(np.sum(x**2) / n - xbar**2))
    wi = np.asarray(w.sum(axis=1)).ravel()
    wij_xj = w @ x
    denom_term = (n * wi - wi**2) / (n - 1)
    denom = s * np.sqrt(np.maximum(denom_term, 0))
    z = np.divide(wij_xj - xbar * wi, denom, out=np.zeros_like(wij_xj), where=denom > 0)
    p = 2 * norm.sf(np.abs(z))
    p_adj = multipletests(p, method="fdr_bh")[1]

    bins = np.zeros(n, dtype=int)
    signs = np.where(z >= 0, 1, -1)
    bins[p_adj <= 0.10] = 1
    bins[p_adj <= 0.05] = 2
    bins[p_adj <= 0.01] = 3
    bins = bins * signs

    gi = pd.DataFrame(
        {
            "FID_GRID": valid["FID_GRID"].to_numpy(),
            "GiZScore": z,
            "GiPValue": p,
            "GiPAdj": p_adj,
            "Gi_Bin": bins,
        }
    )
    out = out.merge(gi, on="FID_GRID", how="left")
    return out


def classify(gdf: gpd.GeoDataFrame, min_cl: int) -> gpd.GeoDataFrame:
    out = gdf.copy()
    out["grid_type"] = "low_observation"
    valid = out["cl_count"] >= min_cl
    out.loc[valid, "grid_type"] = "general"
    hot = valid & (out["Gi_Bin"] >= GI_BIN_THRESHOLD) & (out["residual"] > 0)
    cold = valid & (out["Gi_Bin"] <= -GI_BIN_THRESHOLD) & (out["residual"] < 0)
    out.loc[hot, "grid_type"] = "corrected_hotspot"
    out.loc[cold, "grid_type"] = "corrected_coldspot"
    return out


def run_one(gstats: gpd.GeoDataFrame, grid_km: int, min_cl: int) -> RunResult:
    print(f"\n=== Running {grid_km} km, min_cl={min_cl} ===")
    distance_m = grid_km * 2 * 1000

    modeled, ols_metrics = fit_quad_ols(gstats, min_cl)
    moran = morans_i(modeled, distance_m)
    modeled = gi_star(modeled, distance_m)
    modeled = classify(modeled, min_cl)

    out_name = f"module2_{grid_km}km_{TAG}_cl{min_cl}"
    gpkg_path = OUT_DIR / f"{out_name}.gpkg"
    csv_path = OUT_DIR / f"{out_name}.csv"
    report_path = OUT_DIR / f"{out_name}_report.md"

    if gpkg_path.exists():
        gpkg_path.unlink()
    modeled.to_file(gpkg_path, layer=out_name, driver="GPKG")
    modeled.drop(columns="geometry").to_csv(csv_path, index=False)

    counts = modeled["grid_type"].value_counts()
    report = [
        f"# Module 2 rerun report: {grid_km} km, min_cl={min_cl}",
        "",
        f"- Season/effort tag: `{TAG}`",
        f"- Diversity field: `{DIVERSITY_FIELD}`",
        f"- Valid cells: {ols_metrics['n_valid']}",
        f"- Adjusted R2: {ols_metrics['adj_r2']:.4f}",
        f"- log_cl_c coef: {ols_metrics['coef_log_cl_c']:.4f}, robust p={ols_metrics['robust_p_log_cl_c']:.4g}",
        f"- log_cl_sq coef: {ols_metrics['coef_log_cl_sq']:.4f}, robust p={ols_metrics['robust_p_log_cl_sq']:.4g}",
        f"- VIF log_cl_c/log_cl_sq: {ols_metrics['vif_log_cl_c']:.3f} / {ols_metrics['vif_log_cl_sq']:.3f}",
        f"- Moran I: {moran['moran_i']:.4f}, z={moran['moran_z']:.3f}, permutation p={moran['moran_p']:.4f}",
        "",
        "## Classification counts",
        "",
        counts.to_string(),
        "",
        "## Outputs",
        "",
        f"- GeoPackage: `{gpkg_path}`",
        f"- CSV: `{csv_path}`",
    ]
    report_path.write_text("\n".join(report), encoding="utf-8")

    print(f"  Adj R2: {ols_metrics['adj_r2']:.3f}")
    print(
        f"  Quadratic coef: {ols_metrics['coef_log_cl_sq']:.3f} "
        f"(robust p={ols_metrics['robust_p_log_cl_sq']:.3g})"
    )
    print(
        f"  Moran I: {moran['moran_i']:.3f}, z={moran['moran_z']:.2f}, "
        f"p={moran['moran_p']:.3f}"
    )
    print("  Classification:")
    print(counts.to_string())
    print(f"  Wrote: {gpkg_path}")

    return RunResult(
        grid_km=grid_km,
        min_cl=min_cl,
        total_cells=int(len(modeled)),
        valid_cells=int(ols_metrics["n_valid"]),
        hotspot_cells=int(counts.get("corrected_hotspot", 0)),
        coldspot_cells=int(counts.get("corrected_coldspot", 0)),
        general_cells=int(counts.get("general", 0)),
        moran_i=float(moran["moran_i"]),
        moran_z=float(moran["moran_z"]),
        moran_p=float(moran["moran_p"]),
        adj_r2=float(ols_metrics["adj_r2"]),
        quad_coef=float(ols_metrics["coef_log_cl_sq"]),
        quad_p_robust=float(ols_metrics["robust_p_log_cl_sq"]),
        output_gpkg=gpkg_path,
        stats_csv=OUT_DIR / f"module2_{grid_km}km_{TAG}_cl{min_cl}.csv",
    )


def main() -> None:
    ensure_dirs()
    sampling_f, birds_f = read_and_filter_inputs()
    study_one = dissolved_study_area()

    results: list[RunResult] = []
    for grid_km in GRID_SIZES_KM:
        print(f"\n=== Preparing {grid_km} km grid/stats ===")
        grid = build_grid(study_one, grid_km)
        grid_path = PROCESSED_DIR / f"grid_{grid_km}km_{TAG}.gpkg"
        if grid_path.exists():
            grid_path.unlink()
        grid.to_file(grid_path, layer=f"grid_{grid_km}km_{TAG}", driver="GPKG")
        print(f"  Wrote grid: {grid_path}")

        gstats = calculate_grid_stats(grid, sampling_f, birds_f, grid_km)
        stats_gpkg = OUT_DIR / f"grid_stats_{grid_km}km_{TAG}.gpkg"
        if stats_gpkg.exists():
            stats_gpkg.unlink()
        gstats.to_file(stats_gpkg, layer=f"grid_stats_{grid_km}km_{TAG}", driver="GPKG")
        print(f"  Wrote stats GPKG: {stats_gpkg}")

        for min_cl in MIN_CL_VALUES:
            results.append(run_one(gstats, grid_km, min_cl))

    summary = pd.DataFrame([r.__dict__ for r in results])
    summary["output_gpkg"] = summary["output_gpkg"].astype(str)
    summary["stats_csv"] = summary["stats_csv"].astype(str)
    summary_path = OUT_DIR / f"module2_{TAG}_summary.csv"
    summary.to_csv(summary_path, index=False)
    print("\n=== Rerun summary ===")
    print(
        summary[
            [
                "grid_km",
                "min_cl",
                "valid_cells",
                "hotspot_cells",
                "coldspot_cells",
                "adj_r2",
                "quad_coef",
                "moran_i",
                "moran_z",
                "moran_p",
            ]
        ].to_string(index=False)
    )
    print(f"\nWrote summary: {summary_path}")


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    main()
