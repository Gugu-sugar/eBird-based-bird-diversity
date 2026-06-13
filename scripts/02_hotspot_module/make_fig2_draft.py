# -*- coding: utf-8 -*-
"""Create a cartographic draft for Module 2 Fig. 2.

This is a static review draft, not a replacement for final ArcGIS Pro layout.
It uses a residual background plus significant hot/cold spot overlays so the
map does not look empty when only a few cells are significant.
"""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import Patch


ROOT = Path.cwd()
GRID_PATH = ROOT / "outputs/module2_rerun/module2_20km_21_25_allyear_effort_cl5.gpkg"
STUDY_PATH = ROOT / "data/boundaries/study_area.shp"
NATIONAL_PATH = ROOT / "data/boundaries/national_boundary/全国.shp"
OUT = ROOT / "outputs/figures/fig2_corrected_diversity_hotspot_draft_cn.png"
CRS = "ESRI:102025"


def setup_font() -> None:
    for fp in [
        r"C:/Windows/Fonts/msyh.ttc",
        r"C:/Windows/Fonts/simhei.ttf",
        r"C:/Windows/Fonts/simsun.ttc",
    ]:
        path = Path(fp)
        if path.exists():
            font_manager.fontManager.addfont(str(path))
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=str(path)).get_name()
            break
    plt.rcParams["axes.unicode_minus"] = False


def add_inset(fig, national, study, valid, hot, cold, norm, target, pos, title):
    ax = fig.add_axes(pos)
    ax.set_facecolor("#f7fbff")
    if len(target) == 0:
        return
    bx = target.total_bounds
    width = bx[2] - bx[0]
    height = bx[3] - bx[1]
    pad = max(width, height) * 1.7 + 50_000
    cx = (bx[0] + bx[2]) / 2
    cy = (bx[1] + bx[3]) / 2
    ax.set_xlim(cx - pad, cx + pad)
    ax.set_ylim(cy - pad, cy + pad)

    if national is not None:
        national.plot(ax=ax, color="#f1f1f1", edgecolor="none", zorder=0)
    study.plot(ax=ax, color="#fbfbfb", edgecolor="#9a9a9a", linewidth=0.45, zorder=1)
    valid.plot(
        ax=ax,
        column="residual",
        cmap="RdBu_r",
        norm=norm,
        alpha=0.38,
        linewidth=0.12,
        edgecolor="white",
        zorder=2,
    )
    hot.plot(ax=ax, facecolor="#b2182b", edgecolor="#7f0000", linewidth=0.7, zorder=5)
    cold.plot(ax=ax, facecolor="#2166ac", edgecolor="#08306b", linewidth=0.7, zorder=5)
    study.boundary.plot(ax=ax, color="#777777", linewidth=0.45, zorder=6)
    ax.set_title(title, fontsize=9, loc="left", pad=2)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_edgecolor("#888888")
        spine.set_linewidth(0.7)


def main() -> None:
    setup_font()
    OUT.parent.mkdir(parents=True, exist_ok=True)

    grid = gpd.read_file(GRID_PATH).to_crs(CRS)
    study = gpd.read_file(STUDY_PATH).to_crs(CRS)
    try:
        national = gpd.read_file(NATIONAL_PATH).to_crs(CRS)
    except Exception:
        national = None

    valid = grid[grid["grid_type"] != "low_observation"].copy()
    low = grid[grid["grid_type"] == "low_observation"].copy()
    hot = grid[grid["grid_type"] == "corrected_hotspot"].copy()
    cold = grid[grid["grid_type"] == "corrected_coldspot"].copy()

    minx, miny, maxx, maxy = study.total_bounds
    padx = (maxx - minx) * 0.04
    pady = (maxy - miny) * 0.04
    extent = (minx - padx, maxx + padx, miny - pady, maxy + pady)

    fig = plt.figure(figsize=(12.5, 8.2), dpi=220)
    ax = fig.add_axes([0.04, 0.08, 0.68, 0.84])
    ax.set_facecolor("#f7fbff")

    if national is not None:
        national.plot(ax=ax, color="#f1f1f1", edgecolor="none", zorder=0)
    study.plot(ax=ax, color="#fbfbfb", edgecolor="#8a8a8a", linewidth=0.55, zorder=1)

    vmax = np.nanpercentile(np.abs(valid["residual"]), 96)
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax)
    valid.plot(
        ax=ax,
        column="residual",
        cmap="RdBu_r",
        norm=norm,
        alpha=0.34,
        linewidth=0.08,
        edgecolor="#ffffff",
        zorder=2,
    )
    low.plot(ax=ax, facecolor="#d9d9d9", edgecolor="white", linewidth=0.04, alpha=0.16, zorder=1.5)
    hot.plot(ax=ax, facecolor="#b2182b", edgecolor="#7f0000", linewidth=0.55, zorder=5)
    cold.plot(ax=ax, facecolor="#2166ac", edgecolor="#08306b", linewidth=0.55, zorder=5)
    study.boundary.plot(ax=ax, color="#6f6f6f", linewidth=0.55, zorder=6)

    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("2021-2025年中国东部沿海校正鸟类多样性冷热点格局", fontsize=15, loc="left", pad=10, weight="bold")
    ax.text(
        0.0,
        1.006,
        "20 km网格；全年complete checklist；标准努力过滤；二次项校正观测努力；Getis-Ord Gi* (FDR)",
        transform=ax.transAxes,
        fontsize=8.5,
        color="#4d4d4d",
    )

    # Scale bar
    bar_len = 300_000
    x0 = extent[0] + (extent[1] - extent[0]) * 0.06
    y0 = extent[2] + (extent[3] - extent[2]) * 0.055
    ax.plot([x0, x0 + bar_len], [y0, y0], color="#222222", lw=2.2, solid_capstyle="butt", zorder=10)
    ax.plot([x0, x0], [y0 - 16_000, y0 + 16_000], color="#222222", lw=1, zorder=10)
    ax.plot([x0 + bar_len, x0 + bar_len], [y0 - 16_000, y0 + 16_000], color="#222222", lw=1, zorder=10)
    ax.text(x0 + bar_len / 2, y0 - 52_000, "300 km", ha="center", va="top", fontsize=8, color="#222222")

    # North arrow
    nx = extent[0] + (extent[1] - extent[0]) * 0.085
    ny = extent[2] + (extent[3] - extent[2]) * 0.14
    ax.annotate(
        "N",
        xy=(nx, ny + 90_000),
        xytext=(nx, ny),
        ha="center",
        va="center",
        fontsize=9,
        arrowprops=dict(arrowstyle="-|>", color="#333333", lw=1.2),
        color="#333333",
    )

    # Legend panel
    leg_ax = fig.add_axes([0.75, 0.61, 0.22, 0.29])
    leg_ax.axis("off")
    leg_ax.text(0, 1.0, "图例", fontsize=11, weight="bold", va="top")
    handles = [
        Patch(facecolor="#b2182b", edgecolor="#7f0000", label="校正后热点（Gi_Bin >= 3）"),
        Patch(facecolor="#2166ac", edgecolor="#08306b", label="校正后冷点（Gi_Bin <= -3）"),
        Patch(facecolor="#fddbc7", edgecolor="white", alpha=0.55, label="正残差背景"),
        Patch(facecolor="#d1e5f0", edgecolor="white", alpha=0.55, label="负残差背景"),
        Patch(facecolor="#d9d9d9", edgecolor="none", alpha=0.35, label="低观测网格"),
    ]
    leg_ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0, 0.88), frameon=False, fontsize=8.5, handlelength=1.4, borderpad=0.2, labelspacing=0.65)
    leg_ax.text(0, 0.07, "注：红/蓝显著格为最终结论；\n浅色背景仅显示残差方向，\n用于避免图面信息过空。", fontsize=8, color="#555555", va="bottom")

    add_inset(fig, national, study, valid, hot, cold, norm, hot, [0.75, 0.34, 0.22, 0.21], "热点局部")
    add_inset(fig, national, study, valid, hot, cold, norm, cold, [0.75, 0.09, 0.22, 0.21], "上海冷点局部")

    labels = [
        ("渤海湾", 118.2, 39.0),
        ("苏北沿海", 120.8, 33.0),
        ("上海", 121.45, 31.2),
        ("天津", 117.2, 39.1),
        ("北京", 116.4, 39.9),
    ]
    pts = gpd.GeoDataFrame(
        {"name": [item[0] for item in labels]},
        geometry=gpd.points_from_xy([item[1] for item in labels], [item[2] for item in labels]),
        crs="EPSG:4326",
    ).to_crs(CRS)
    for name, geom in zip(pts["name"], pts.geometry):
        ax.text(
            geom.x,
            geom.y,
            name,
            fontsize=7.2,
            color="#3a3a3a",
            ha="center",
            va="center",
            zorder=20,
            bbox=dict(facecolor="white", edgecolor="none", alpha=0.55, pad=0.8),
        )

    fig.text(0.04, 0.025, "数据：eBird EBD relApr-2026；投影：Asia Albers Equal Area Conic；网格尺度：20 km。", fontsize=7.5, color="#555555")
    fig.savefig(OUT, dpi=220, bbox_inches="tight", facecolor="white")
    print(OUT)


if __name__ == "__main__":
    main()

