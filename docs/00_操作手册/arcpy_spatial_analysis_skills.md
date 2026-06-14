# ArcPy 与空间分析操作踩坑总结

> 覆盖范围：本项目（中国东部沿海鸟类多样性空间分析）所有对话中遇到的 ArcPy、GEE、GDAL、空间统计工具问题。  
> ArcGIS Pro 版本：3.x；Python：ArcGIS Pro 内置 arcgispro-py3 环境。

---

## 1. 环境与运行方式

### 1.1 ArcGIS Pro Python 可执行文件路径

```powershell
C:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\python.exe
```

所有 ArcPy 脚本必须用此 Python 运行，不能用系统 Python 或 conda 默认环境。

```powershell
# 正确运行方式
$env:PYTHONIOENCODING="utf-8"
& "C:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\python.exe" script.py
```

### 1.2 中文路径乱码

**问题**：PowerShell heredoc（`@"…"@`）传入含中文字符的路径时，Python 接收到的是乱码（`????`），导致文件不存在。

**规避方法**：
- 将脚本写入 `.py` 文件，再用 `python script.py` 运行，不要用 heredoc 传脚本代码。
- 路径中有中文时，不要在 PowerShell 内用字符串拼接传给 Python。

```powershell
# ❌ 会乱码
$script = @"
path = r'C:\Desktop\空间分析\项目'
"@
$script | python

# ✅ 正确
python "C:\Desktop\空间分析\项目\script.py"
```

### 1.3 中文 print 报 GBK 错误

**问题**：`UnicodeEncodeError: 'gbk' codec can't encode character '✓'`（✓ 等 Unicode 字符）

**解决**：在运行前设置 `$env:PYTHONIOENCODING="utf-8"`，每次新开终端都需要重新设置。

### 1.4 ArcGIS Pro 文件锁

运行 ArcPy 脚本时，如果 ArcGIS Pro 正在打开同一 GPKG 或 GDB 文件，会导致锁定错误。

**规则：运行脚本前必须在 ArcGIS Pro 中关闭或移除相关图层。**

---

## 2. GeoPackage（GPKG）与 ArcPy 的兼容性问题

这是本项目最密集的坑区，全部来自 Module 4 对 20km GPKG 的操作。

### 2.1 GPKG 在 ArcPy 中的正确引用路径

**问题**：直接把 `.gpkg` 文件路径传给 ArcPy 工具会报"数据集不存在或不受支持"。

**原因**：GPKG 是容器，需要指定到内部图层。

```python
# ❌ 错误 — ArcPy 不认裸 GPKG 路径
HS_OUT = r"path\to\file.gpkg"
arcpy.management.MakeFeatureLayer(HS_OUT, "lyr")

# ✅ 正确 — 带图层名
GPKG_LAYER = r"path\to\file.gpkg\layer_name"
arcpy.management.MakeFeatureLayer(GPKG_LAYER, "lyr")
```

**如何知道图层名**：用 sqlite3 查询：

```python
import sqlite3
conn = sqlite3.connect(r"path\to\file.gpkg")
cur = conn.cursor()
cur.execute("SELECT table_name FROM gpkg_contents")
print(cur.fetchall())
conn.close()
```

或者用 `os.path.join(gpkg_path, layer_name)`，该方法在 Windows 路径下等价于 `gpkg_path\layer_name`。

### 2.2 ListFields 不接受 GPKG 文件路径

```python
# ❌ RuntimeError: 异常错误
arcpy.ListFields(gpkg_path)

# ✅ 用带图层名的路径
arcpy.ListFields(gpkg_layer_path)
```

### 2.3 GPKG 字段的 BigInteger 类型限制

**问题**：GPKG 内 SQLite `INTEGER` 字段在 ArcPy 中显示为 `BigInteger`（64 位）。`ZonalStatisticsAsTable` 的 zone_field 只接受 `Long`（32 位）或 `String`，拒绝 `BigInteger`。

**错误信息**：`ERROR 000864: 区域字段: 输入不在定义的属性域内。ERROR 000889: 字段类型无效。`

**解决方案**：将 GPKG 图层复制到 GDB，在 GDB 副本中新增 LONG 类型字段作为 zone_field：

```python
# 1. 复制到 GDB
ZONE_FC = os.path.join(GDB, "grid_zone_ref")
arcpy.management.CopyFeatures(GPKG_LAYER, ZONE_FC)

# 2. 添加 LONG 字段（ArcGIS 的 Long = 32-bit integer）
arcpy.management.AddField(ZONE_FC, "ZONE_ID", "LONG")
arcpy.management.CalculateField(ZONE_FC, "ZONE_ID", "!FID_GRID!", "PYTHON3")

# 3. 用 ZONE_FC + ZONE_ID 做 ZonalStatisticsAsTable
ZonalStatisticsAsTable(ZONE_FC, "ZONE_ID", proj_ras, zs_table, "MEAN")

# 4. Join 回 GPKG 时，用 GPKG 的 FID_GRID 匹配 zs_table 的 ZONE_ID（值相等）
arcpy.management.JoinField(
    in_data=GPKG_LAYER, in_field="FID_GRID",
    join_table=zs_table, join_field="ZONE_ID",
    fields=["MEAN"]
)
```

### 2.4 AlterField 在 GPKG 上失败

**问题**：`AlterField` 在 GPKG 上报 `ERROR 001625: 更改字段可为空失败`。

**原因**：SQLite ALTER TABLE 不支持修改列的可空性约束，而 AlterField 内部会尝试此操作。

**替代方案**：用 AddField + CalculateField + DeleteField 实现字段重命名：

```python
# ❌ 在 GPKG 上失败
arcpy.management.AlterField(GPKG_LAYER, "MEAN", "ndvi_mean", "ndvi_mean")

# ✅ 替代方案
arcpy.management.AddField(GPKG_LAYER, "ndvi_mean", "DOUBLE")
arcpy.management.CalculateField(GPKG_LAYER, "ndvi_mean", "!MEAN!", "PYTHON3")
arcpy.management.DeleteField(GPKG_LAYER, "MEAN")
```

### 2.5 CalculateField 表达式中 `!=` 被误解析

**问题**：`!fieldname! != 0` 中的 `!=` 被 ArcPy 的字段替换机制误读，`!=` 的 `!` 被当作新字段引用的开始符号，导致表达式语法错误。

```python
# ❌ ArcPy 把 != 中的 ! 当字段引用符，语法错误
"(!ndvi_std! / !ndvi_mean!) if (!ndvi_mean! and !ndvi_mean! != 0) else None"

# ✅ 改用 > 0 规避
"(!ndvi_std! / !ndvi_mean!) if (!ndvi_mean! and !ndvi_mean! > 0) else None"

# ✅ 或利用 Python falsiness（0 和 None 都为假）
"(!ndvi_std! / !ndvi_mean!) if !ndvi_mean! else None"
```

### 2.6 TableToTable 导出 GPKG 属性表

```python
# 用带图层名的路径，不用裸 GPKG 路径
arcpy.conversion.TableToTable(
    in_rows  = GPKG_LAYER,   # 而非 HS_OUT
    out_path = r"C:\path\to\dir",
    out_name = "output.csv"
)
```

---

## 3. ZonalStatisticsAsTable

### 3.1 必须传入 FeatureLayer，不能传裸文件路径（GDB 可以，GPKG 不行）

**问题**：即使使用带图层名的 GPKG 路径，直接传入 `ZonalStatisticsAsTable` 仍可能失败。

**安全做法**：先 `MakeFeatureLayer`，再用图层名作为 `in_zone_data`：

```python
arcpy.management.MakeFeatureLayer(GPKG_LAYER, "zone_lyr")
ZonalStatisticsAsTable(
    in_zone_data    = "zone_lyr",
    zone_field      = "FID_GRID",
    in_value_raster = proj_ras,
    out_table       = zs_table,
    statistics_type = "MEAN"
)
```

但 zone_field 的类型限制（见 2.3）在此时仍适用。最终解决方案是用 GDB 副本 + LONG 字段（见 2.3）。

---

## 4. ArcPy Spatial Statistics 工具正确函数名

ArcGIS Pro 3.x 中，部分工具函数名与文档或旧代码不一致。

| 工具 | ❌ 错误名 | ✅ 正确名 |
|------|---------|---------|
| 普通最小二乘回归 | `arcpy.stats.OLS` | `arcpy.stats.OrdinaryLeastSquares` |
| 随机森林 Forest | `prediction_type="TRAIN_ONLY"` | `prediction_type="TRAIN"` |
| 随机森林 Forest | `treat_variable_as_categoric` | `treat_variable_as_categorical` |
| 随机森林 Forest | `explanatory_variable_importance` | `output_importance_table` |
| 随机森林 Forest | `max_depth` | `maximum_depth` |
| 随机森林 Forest | `random_variables=0` | 省略该参数（0 超出有效范围） |
| 随机森林 Forest | `maximum_depth=0` | 省略该参数（0 超出有效范围） |
| GWR | `scale_color_breaks` | 不存在，删除 |
| GWR | `output_cell_size` | 不存在，删除 |

### 4.1 ⚠ Forest 的 `percentage_for_training` 实为"验证集占比"（范围 0–50）

**坑**：参数名叫 `percentage_for_training`，直觉以为是"训练占比"，于是想设 70。但实际有效范围是 **0–50**，设 70 直接报错：

```
ERROR 000854: 该值超出了 0 到 50 的范围。
```

**真相**：该参数表示"留作验证（test）的百分比"。`percentage_for_training = 30` 表示 **30% 留作验证、70% 用于训练**。所以要 70/30 训练验证比，应填 **30**，不是 70。范围上限 50 正说明它是验证占比（验证集不会超过一半）。

```python
# ✅ 70% 训练 / 30% 验证
arcpy.stats.Forest(..., percentage_for_training=30, ...)
```

### 4.2 GWR 输出字段命名与诊断指标提取

ArcGIS Pro 旧版 `GeographicallyWeightedRegression` 输出要素类字段：
- `LocalR2`（局部拟合优度，注意是 `LocalR2` 不是 `Local_R2`）
- 系数字段命名为 `C1_<var>, C2_<var>, …`（按变量顺序编号），标准误为 `StdErrC1_<var>…`
- 残差字段 `Residual`、标准化残差 `StdResid`

```python
import re
fields = [f.name for f in arcpy.ListFields(GWR_OUT)]
coef_fields = [f for f in fields if re.match(r"^C\d+_", f)]   # 排除 StdErrCn_
```

**全局诊断（R²、AICc、带宽/邻居数）不在字段里，而在 GP 消息中**，跑完用 `arcpy.GetMessages()` 打印。

**SpatialAutocorrelation 的 Moran's I / z / p 也优先从 `arcpy.GetMessages()` 读**——`result.getOutput(i)` 的索引顺序容易错位（会把报告 html / 输出图层路径当成 z、p 返回）。

### 4.3 方法学坑：公民科学数据回归必须先做努力校正

eBird 等公民科学多样性指标与观测努力强相关（本项目 `corr(freq_H, log_cl)=0.52`）。直接用原始多样性作因变量回归环境变量，会把"高努力"的方差错误归因给与努力共线的环境变量（本项目中 NDVI 被错误识别为强负向驱动 p<0.001，努力校正后 p=0.71 消失）。

**正确做法**：用"努力模型（如 `H ~ log_cl + log_cl²`）的残差"作因变量，该残差与努力正交（corr≈0），且与 Gi* 热点定义一致。VIF 也必须在与回归完全相同的样本上计算。

**通用技巧**：如果不确定参数名，用 `inspect.signature` 列出：

```python
import arcpy, inspect
sig = inspect.signature(arcpy.stats.Forest)
for name in sig.parameters:
    print(name)
```

---

## 5. GEE（Google Earth Engine）Python API

### 5.1 earthengine CLI 路径

```
C:\Users\25316\AppData\Roaming\Python\Python313\Scripts\earthengine.exe
```

不在 PATH 中，需要用全路径调用：
```powershell
& "C:\Users\25316\AppData\Roaming\Python\Python313\Scripts\earthengine.exe" authenticate
```

### 5.2 导出类型统一（Float32 混合类型错误）

**问题**：GEE 导出时报 `"Exported bands must have compatible data types; found inconsistent types: Float64 and Float32"`

**原因**：不同数据集原始类型不同（MODIS=Float32，SRTM=Int16，ESA WorldCover=Uint8），`.multiply(100)` 后类型可能升为 Float64。

**解决**：对每个波段调用 `.toFloat()` 再 `addBands`：

```python
stack = (ndvi_mean.toFloat()
         .addBands(ndvi_std.toFloat())
         .addBands(water_pct.toFloat())
         .addBands(ntl_mean.toFloat())
         .addBands(elev_mean.toFloat())
         .addBands(urban_pct.multiply(100).toFloat().rename("urban_pct"))
         .addBands(wetland_pct.multiply(100).toFloat().rename("wetland_pct")))
```

### 5.3 GEE 项目 ID

项目 ID：`clever-airship-499306-j6`

初始化时必须传入：
```python
ee.Initialize(project='clever-airship-499306-j6')
```

### 5.4 查询 GEE 任务状态

```python
import ee
ee.Initialize(project='clever-airship-499306-j6')
s = ee.batch.Task.list()[0].status()
print(s['state'], '|', s.get('error_message', ''))
```

---

## 6. AWS CLI

### 6.1 路径

```
C:\Program Files\Amazon\AWSCLIV2\aws.exe
```

不在 PATH 中，脚本中需定义：
```python
AWS_CMD = r"C:\Program Files\Amazon\AWSCLIV2\aws.exe"
# 替换所有 ["aws", ...] 为 [AWS_CMD, ...]
subprocess.run([AWS_CMD, "s3", "cp", ...])
```

---

## 7. GDAL（osgeo.gdal）拆分多波段 TIF

**用途**：将 GEE 导出的多波段 TIF 拆分为单波段 TIF。

```python
from osgeo import gdal

BAND_MAP = {
    1: "ndvi_mean_2021_2025.tif",
    2: "ndvi_std_2021_2025.tif",
    3: "water_occurrence_gt50.tif",
    4: "viirs_ntl_mean_2021_2025.tif",
    5: "srtm_elevation.tif",
    6: "esa_worldcover_urban_pct.tif",
    7: "esa_worldcover_wetland_pct.tif",
}

src = gdal.Open(input_tif)
for band_idx, out_name in BAND_MAP.items():
    gdal.Translate(
        out_path,
        src,
        bandList=[band_idx],
        creationOptions=["COMPRESS=LZW", "TILED=YES"]
    )
```

---

## 8. 坐标系

本项目统一使用 **CGCS2000 Albers**：

```python
SR_ALBERS = arcpy.SpatialReference(4528)
# 等价于 ESRI:102025
```

所有环境栅格重投影时传入此 SR，与网格 GPKG 坐标系保持一致：

```python
arcpy.management.ProjectRaster(
    in_raster       = tif_path,
    out_raster      = proj_ras,
    out_coor_system = SR_ALBERS,
    resampling_type = "BILINEAR"  # 连续变量用双线性
)
```

---

## 9. Matplotlib 中文字体

**问题**：ArcGIS Pro 内置 Python 环境的 matplotlib 默认字体 DejaVu Sans 不含汉字，中文标签显示为方块。

**解决方案 A（推荐）**：改用英文标签，避免字体问题：
```python
ax.set_xlabel("Variable Importance (%)")
ax.set_title("Random Forest Variable Importance")
```

**解决方案 B**：指定中文字体：
```python
import matplotlib
matplotlib.rcParams['font.family'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
```

---

## 10. 常见调试技巧

### 10.1 检查 GPKG 内容（不依赖 ArcPy）

```python
import sqlite3
conn = sqlite3.connect(gpkg_path)
cur = conn.cursor()
# 列出所有图层
cur.execute("SELECT table_name, data_type FROM gpkg_contents")
# 查看字段
cur.execute(f"PRAGMA table_info(layer_name)")
conn.close()
```

### 10.2 检查 ArcPy 工具参数名

```python
import arcpy, inspect
sig = inspect.signature(arcpy.stats.Forest)
print(list(sig.parameters.keys()))
```

### 10.3 检查字段类型（识别 BigInteger 等问题）

```python
for f in arcpy.ListFields(layer_path):
    print(f.name, f.type, f.length)
```

### 10.4 Exists 检查时中文路径的坑

`arcpy.Exists()` 会因编码问题对含中文字符的路径返回 False（即使文件存在）。验证文件存在优先用 `os.path.exists()`。
