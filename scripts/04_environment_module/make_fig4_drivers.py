# -*- coding: utf-8 -*-
"""模块4 环境驱动因素分析图（中文）。

产出两张图：
  fig4a_driver_effects_cn.png  —— 驱动因素效应总览（OLS 标准化系数 + RF 重要性）
  fig4b_gwr_spatial_cn.png     —— GWR 环境驱动空间格局（4 面板，叠加模块2 热点轮廓）

风格沿用 scripts/02_hotspot_module/make_fig2_draft.py：
geopandas + matplotlib、CRS=ESRI:102025、中文字体、全国_dissolve 淡青底、研究区描边。
"""
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import TwoSlopeNorm, Normalize
import statsmodels.api as sm

ROOT = Path(r"C:\Users\25316\Desktop\空间分析\小项目")
GDB = ROOT / "outputs" / "analysis.gdb"
CSV = ROOT / "data" / "interim" / "grid_analysis.csv"
HOT_GPKG = ROOT / "outputs" / "module2_rerun" / "module2_12km_areaM_allyear_effort_cl5.gpkg"
STUDY = ROOT / "data" / "boundaries" / "study_area_m.shp"   # 排除闽粤的新研究区
NATION = ROOT / "data" / "boundaries" / "national_boundary" / "全国_dissolve.shp"
FIG_DIR = ROOT / "outputs" / "figures"
CRS = "ESRI:102025"
NATION_FILL = "#E0F2F1"          # RGB(224,242,241)

VARS = ["tidal_pct", "coast_dist", "wetland_pct", "elev_mean", "ntl_mean"]
CN = {"tidal_pct": "潮间带比例", "coast_dist": "距海岸线", "wetland_pct": "湿地比例",
      "elev_mean": "海拔", "ntl_mean": "夜间灯光"}
# RF 变量重要性（来自 outputs/analysis.gdb/rf_importance，12km 运行结果）
RF_IMP = {"elev_mean": 26.1, "ntl_mean": 22.2, "coast_dist": 21.1,
          "tidal_pct": 20.1, "wetland_pct": 10.6}

POS = "#b2182b"   # 正效应（红，呼应 fig2 热点）
NEG = "#2166ac"   # 负效应（蓝，呼应 fig2 冷点）


def setup_font():
    for fp in [r"C:/Windows/Fonts/msyh.ttc", r"C:/Windows/Fonts/simhei.ttf",
               r"C:/Windows/Fonts/simsun.ttc"]:
        if Path(fp).exists():
            font_manager.fontManager.addfont(fp)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=fp).get_name()
            break
    plt.rcParams["axes.unicode_minus"] = False


def std_ols():
    """在回归同样本上算 OLS 标准化系数 + 95%CI + p。"""
    df = pd.read_csv(CSV)
    base = df[(df["cl_count"] >= 5) & df["residual"].notna()].dropna(subset=VARS).copy()
    Z = (base[VARS] - base[VARS].mean()) / base[VARS].std()
    y = (base["residual"] - base["residual"].mean()) / base["residual"].std()
    m = sm.OLS(y, sm.add_constant(Z)).fit()
    ci = m.conf_int().loc[VARS]
    return pd.DataFrame({"beta": m.params[VARS], "lo": ci[0], "hi": ci[1],
                         "p": m.pvalues[VARS]}), len(base)


def stars(p):
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.1 else ""


# ════════════════════════ 图4a 驱动因素效应总览 ════════════════════════
def fig4a():
    coef, n = std_ols()
    coef = coef.loc[sorted(VARS, key=lambda v: coef.loc[v, "beta"])]  # 按系数排序

    fig, (axL, axR) = plt.subplots(1, 2, figsize=(11.2, 5.0), dpi=200)

    # 左：OLS 标准化系数 forest plot
    ys = np.arange(len(coef))
    for i, (v, row) in enumerate(coef.iterrows()):
        c = POS if row["beta"] >= 0 else NEG
        axL.plot([row["lo"], row["hi"]], [i, i], color=c, lw=1.8, zorder=2)
        axL.scatter(row["beta"], i, color=c, s=55, zorder=3, edgecolor="white", linewidth=0.8)
        axL.text(row["hi"] + 0.012, i, f"{row['beta']:+.3f}{stars(row['p'])}",
                 va="center", fontsize=9, color=c)
    axL.axvline(0, color="#888888", ls="--", lw=1, zorder=1)
    axL.set_yticks(ys)
    axL.set_yticklabels([CN[v] for v in coef.index], fontsize=10)
    axL.set_xlabel("OLS 标准化系数（95% 置信区间）", fontsize=10)
    axL.set_title("(a) 驱动因素效应方向与强度", fontsize=11.5, loc="left", weight="bold")
    axL.margins(x=0.18)
    for s in ["top", "right"]:
        axL.spines[s].set_visible(False)

    # 右：RF 变量重要性
    imp = pd.Series(RF_IMP).reindex(VARS).sort_values()
    bars = axR.barh([CN[v] for v in imp.index], imp.values, color="#4a8db5", height=0.62)
    axR.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=9)
    axR.set_xlabel("随机森林变量重要性（%）", fontsize=10)
    axR.set_xlim(0, max(imp.values) * 1.22)
    axR.set_title("(b) 变量重要性排序", fontsize=11.5, loc="left", weight="bold")
    for s in ["top", "right"]:
        axR.spines[s].set_visible(False)

    fig.suptitle("图4a　沿海鸟类多样性盈余的环境驱动因素", fontsize=14, weight="bold", x=0.02, ha="left")
    fig.text(0.02, 0.005,
             f"因变量：努力校正多样性残差　N={n}　OLS Adj R²=0.325　RF 解释方差≈26%　"
             "正系数(红)=促进盈余，负系数(蓝)=抑制；***p<0.01 **p<0.05 *p<0.1",
             fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])
    for out in [FIG_DIR / "fig4a_driver_effects_cn.png", ROOT / "图4a_环境驱动因素.png"]:
        fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
        print("✓", out)
    plt.close(fig)


# ════════════════════════ 图4b GWR 空间格局 ════════════════════════
def add_scale_north(ax, extent):
    bar = 300_000
    x0 = extent[0] + (extent[1] - extent[0]) * 0.07
    y0 = extent[2] + (extent[3] - extent[2]) * 0.07
    ax.plot([x0, x0 + bar], [y0, y0], color="#222", lw=2, solid_capstyle="butt", zorder=10)
    ax.text(x0 + bar / 2, y0 - 70_000, "300 km", ha="center", va="top", fontsize=7)
    nx = extent[0] + (extent[1] - extent[0]) * 0.085
    ny = extent[2] + (extent[3] - extent[2]) * 0.16
    ax.annotate("N", xy=(nx, ny + 95_000), xytext=(nx, ny), ha="center", va="center",
                fontsize=8.5, arrowprops=dict(arrowstyle="-|>", color="#333", lw=1.1), color="#333")


def fig4b():
    gwr = gpd.read_file(GDB, layer="grid_gwr").to_crs(CRS)
    study = gpd.read_file(STUDY).to_crs(CRS)
    study_diss = study.dissolve()                    # 合并市界 → 研究区外轮廓
    nation = gpd.read_file(NATION).to_crs(CRS)
    grid2 = gpd.read_file(HOT_GPKG).to_crs(CRS)
    hot = grid2[grid2["grid_type"] == "corrected_hotspot"]

    minx, miny, maxx, maxy = study.total_bounds
    px, py = (maxx - minx) * 0.04, (maxy - miny) * 0.04
    extent = (minx - px, maxx + px, miny - py, maxy + py)

    panels = [
        ("LocalR2", "YlGnBu", Normalize(vmin=0.20, vmax=0.58),
         "(a) 局部 R²\n（环境解释力）"),
        ("C1_tidal_pct", "OrRd", Normalize(vmin=0, vmax=0.15),
         "(b) 潮间带系数\n（恒正）"),
        ("C5_ntl_mean", "Blues_r", Normalize(vmin=-0.32, vmax=-0.16),
         "(c) 夜间灯光系数\n（恒负）"),
        ("C3_wetland_pct", "OrRd", Normalize(vmin=0, vmax=0.40),
         "(d) 湿地比例系数\n（恒正）"),
    ]

    fig, axes = plt.subplots(1, 4, figsize=(16.5, 9.6), dpi=200)
    for k, (col, cmap, norm, title) in enumerate(panels):
        ax = axes[k]
        ax.set_facecolor("white")
        nation.plot(ax=ax, color=NATION_FILL, edgecolor="none", zorder=0)
        gwr.plot(ax=ax, column=col, cmap=cmap, norm=norm, linewidth=0.1,
                 edgecolor="white", zorder=2)
        study_diss.boundary.plot(ax=ax, color="#888888", linewidth=0.5, zorder=4)
        hot.boundary.plot(ax=ax, color="#111111", linewidth=1.3, zorder=6)  # 热点轮廓(黑,各底色上均可见)
        ax.set_xlim(extent[0], extent[1])
        ax.set_ylim(extent[2], extent[3])
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(title, fontsize=11, loc="center", weight="bold", pad=4)
        sm_ = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
        cb = fig.colorbar(sm_, ax=ax, orientation="horizontal",
                          fraction=0.045, pad=0.025, shrink=0.92)
        cb.ax.tick_params(labelsize=8)
        if k == 0:
            add_scale_north(ax, extent)

    # 热点轮廓图例
    from matplotlib.lines import Line2D
    fig.legend([Line2D([0], [0], color="#111111", lw=1.6)],
               ["模块2 校正后热点格"], loc="lower right",
               bbox_to_anchor=(0.99, 0.005), frameon=False, fontsize=9)

    fig.suptitle("图4b　环境驱动的空间非平稳性（GWR）", fontsize=15, weight="bold", x=0.02, ha="left")
    fig.text(0.02, 0.028,
             "Local R² 均值 0.359（范围 0.20–0.57）；GWR 残差自相关较 OLS 大幅下降（Moran z=2.14）；"
             "潮间带·湿地恒正，夜间灯光恒负。",
             fontsize=8.5, color="#444444")
    fig.text(0.02, 0.008,
             "数据：eBird EBD relApr-2026；投影：Asia Albers Equal Area Conic（ESRI:102025）；网格 20 km。",
             fontsize=7.5, color="#666666")
    fig.tight_layout(rect=[0, 0.04, 1, 0.94])
    for out in [FIG_DIR / "fig4b_gwr_spatial_cn.png", ROOT / "图4b_GWR环境驱动空间格局.png"]:
        fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
        print("✓", out)
    plt.close(fig)


if __name__ == "__main__":
    setup_font()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig4a()
    fig4b()
    print("完成。")
