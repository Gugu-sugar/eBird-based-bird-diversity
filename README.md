# eBird 鸟类多样性空间分析

本项目利用 eBird 公民科学数据，对中国东部沿海地区鸟类多样性进行空间分析，重点识别经过观测努力校正后的多样性热点、冷点，并为后续环境驱动分析和保护优先分区提供基础。

## 当前状态

- 模块 0：eBird EBD 数据预处理已完成。
- 模块 1：观测点空间探索待做。
- 模块 2：校正多样性热点分析已定稿，最终主图口径为 `排除闽粤研究区(study_area_m) + 2021-2025 全年 + 标准努力过滤 + 12km 网格 + cl>=5 + 二次项努力校正 + Gi* 残差冷热点`（11 热点 / 9 冷点）。
- 模块 3：时空热点演化待做。
- 模块 4：环境驱动分析（OLS/GWR/RF + 探索性回归选变量）已在 12km 新主图上完成，OLS Adj R²=0.325，潮间带·湿地为最强正向驱动。
- 模块 5：BDPI 保护优先分区待做。

更详细的进度以 [docs/项目进度总览.md](docs/项目进度总览.md) 为准。

## 目录结构

```text
docs/       项目概览、操作手册、技术方案、评估报告和汇报材料
scripts/    数据预处理、热点分析、冷点验证、环境驱动分析脚本
tools/      ArcGIS Python 环境辅助脚本
data/       原始、外部、中间和处理后数据，本仓库默认不提交
outputs/    分析结果、图件和报告，本仓库默认不提交
```

## 环境准备

项目脚本主要面向 ArcGIS Pro 自带 Python 环境运行，ArcPy 由 ArcGIS Pro 提供，不应通过 pip 安装。可安装的 Python 依赖见 [requirements.txt](requirements.txt)。

```powershell
tools\install_requirements.bat
tools\verify_arcgis_env.bat
```

## 运行入口

建议先阅读 [docs/00_操作手册/操作顺序.md](docs/00_操作手册/操作顺序.md)。核心脚本按模块组织：

- `scripts/00_data_preparation/`：EBD 与环境数据预处理
- `scripts/02_hotspot_module/`：校正多样性热点分析
- `scripts/03_coldspot_validation/`：冷点验证
- `scripts/04_environment_module/`：环境驱动分析

## 数据说明

`data/` 和 `outputs/` 中包含大型原始数据、处理中间表、GIS 数据库和可复现分析产物，已通过 `.gitignore` 排除。复现实验时请按文档将数据放回对应目录。
