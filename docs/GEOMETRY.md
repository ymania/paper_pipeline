# 立面窗边几何与本地工作台

使用 Gold Coast Building 1 裁剪立面 23。保留 GT-LOD3 原规则的格网尺度 0.25、墙面容差 2.5、所有类别多数表决和平票规则。旧法把连通区外包成矩形。新版提取各扫描行列的两端，以中位数估计四边，利用校准窗的边界中位残差作偏差校正。若同列至少三扇已知窗的两侧边界在一个格网内一致，且候选仅与一个模板相近，则使用模板的左右边界。

## 同楼空间留出

以候选中心是否位于墙高下部 40% 划分，12 窗拟合参数、24 窗评估。切分在第一轮比较前固定。追加窗列模板是在看过第一轮结果和校准窗残差后提出的，属于探索性实验。原始矩形与先前 notebook 复现导出的 36 个窗框逐项核对相同。基线与新法用同一墙面与点云，校正方法额外使用 12 扇已有参考窗。代码在几何拟合时不读测试窗参考坐标。

| 测试 24 窗 | 四边 MAE | 面域 IoU | 每窗面积 MAE |
| --- | ---: | ---: | ---: |
| 原始外接框 | 0.25979 | 0.83059 | 6.69647 |
| 外接框加同样的全局偏差校正 | 0.15956 | 0.89395 | 2.77729 |
| 扫描线中位数 | 0.13170 | 0.93092 | 2.18736 |
| 中位数加全局偏差校正 | 0.11770 | 0.93386 | 1.61160 |
| 加入重复窗列 | 0.06031 | 0.95721 | 1.23217 |

四边 MAE 对配对后的左右上下边绝对误差取平均。IoU 以连续多边形并集计算。五种方法都配对了 24 个测试窗，IoU 门槛 0.5。面积 MAE 取窗面积绝对差后平均。以上单位为源数据长度单位及其平方。追加扰动实验对每个测试窗的观测和参考右边同时外移 0.5 单位，局部校正右边 MAE 为 0.047，窗列校正为 0.466。重复窗列可能掩盖真实改窗，工作台支持切换局部估计。

## 配对耗时

追加等信息对照。原版外接框也使用同样的 12 个已核窗、偏差估计与列模板后，边界 MAE 为 0.09008，新法为 0.06031，相对下降 33.0%。将 9 个窗带任选 3 个校准，其余 6 个测试，共有 84 个重叠切分。相同校准信息下，新旧方法的误差比（旧除以新）最小 1.11、中位 1.77、最大 2.88。84 次均改善，0 次达到三倍。这属于单立面切分敏感性检查。运行 `python -m facade.geo_controls output/benchmark/experiment.json output/benchmark/equal-controls.json` 后重新构建工作台，可在实验页查看并导出逐切分结果。

同机 Windows，固定一个 OpenBLAS 线程。先预热一轮，交替顺序重复 15 轮。基线使用与归档 GML 核对过的旧投票和外接框实现，与新实现共用墙面和 OBJ 输出规格。优化包括批量计数、按需解压 LAZ 字段和轴对齐投影。计时从同一已解析的墙面坐标系开始。

| 范围 | 原版中位 ms | 新版中位 ms |
| --- | ---: | ---: |
| 投影后投票至窗边 | 73.85 | 10.51 |
| 已解压点云至窗边 | 121.00 | 42.05 |
| LAZ 文件至 OBJ 写盘 | 199.89 | 87.63 |

文件至 OBJ 的中位数之比为 43.8%，15 对中有 12 对达到耗时减半。此范围含解压、投影、拟合、已学参数的应用及写盘，校准、SAM、IFC 导出及浏览器渲染另计。见 [逐次耗时与输入指纹](geometry-result.json)。

## 使用

在 Python 3.11 环境安装 `python -m pip install ".[geometry,bim,vision]"`。桌面入口为 `python -m facade.desktop`，使用带 Tk 的 Python。选择已带窗类 3 的 LAS/LAZ 及单块矩形墙面 GML，四角依次为左下、右下、右上、左上，再闭合。栅格与容差使用数据单位。新项目不需要参考窗或校准文件。构建后打开 workbench.html，可旋转、选择、复核窗尺寸，导出清单、OBJ 与记录。文件存储受限时须在关闭前导出记录。自有项目只显示本次拟合结果。

```sh
python -m facade.geometry points.laz wall-carrier.gml output/new
python -m facade.geometry points.laz wall-carrier.gml output/calibrated --offset calibration.json
```

## 重现案例

取 [GT-LOD3 数据与代码](https://github.com/gdslab/GT-LOD3-Benchmark) 的 Gold Coast 测试 LAZ 和 Building_1.gml。两个小型 GML 使用演示包内的 carrier 和旧基线。原基线依据该仓库 4747016 的格网投票、面积筛选和外接框规则。数据论文 DOI 10.5194/isprs-annals-XI-2-2026-293-2026。

```sh
python -m facade.geo_eval bldg_1_lazy_labeled_test.laz wall-carrier.gml Building_1.gml reconstructed-facade.gml output/benchmark --repetitions 15
python -m facade.geo_stress output/benchmark/experiment.json
python -m facade.geo_ifc output/benchmark/experiment.json output/benchmark/facade.ifc --metres-per-unit 0.3048006096012192
python -m facade.workbench output/benchmark/experiment.json output/workbench.html
```

点级弱标签来自 LoD3 参考模型，墙面外轮廓也取自同源模型。本实验检验已标注点云上的几何拟合。跨楼检验见下表。外业真值与人工复核工时仍待验证。IFC 按美国测量英尺换算，假设垂直坐标同单位，以局部原点建模并保存源坐标基。墙厚 0.22 m、玻璃厚 0.025 m 均为展示设定。


## 将源楼校正用于其他建筑

各楼只选点云覆盖点数最多的一面，源楼以外的窗尺寸仅用于评分。[固定评估协议](EXTERNAL-PROTOCOL.md) · [公开运行及原始评分](https://github.com/ymania/paper_pipeline/actions/runs/47845497126) · [逐窗几何、输入哈希与分数](transfer-results/)

| 楼号 | 参考窗数 | 外接框 IoU | 扫描线 IoU | 源楼校正外接框 | 源楼校正扫描线 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 52 | 0.8893 | 0.9397 | 0.9486 | 0.9453 |
| 2 | 45 | 0.9029 | 0.9476 | 0.9480 | 0.9538 |
| 3 | 0 | — | — | — | — |
| 7 | 77 | 0.8650 | 0.9100 | 0.9439 | 0.9257 |
| 有定义的三楼等权平均 | | 0.8857 | 0.9324 | 0.9468 | 0.9416 |

3 号楼的所选面无预测和参考窗，IoU 分母为零。四种方法在四个立面的合计配对均为 174 个正确、零误加、零遗漏。扫描线对未经校正的几何平均改善 0.0468 IoU。两种估计器都从 1 号楼 12 扇已核窗学习各自偏差时，扫描线平均低 0.0052。证据限于同地区且输入弱标签与参考模型同源的立面。

将下列参数附加到上面的工作台构建命令，即可切换四个建筑与四种估计器，查看预测和参考边界。

```sh
python -m facade.workbench output/benchmark/experiment.json output/workbench.html --external docs/transfer-results
```
