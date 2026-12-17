# AutoBIM Studio

从照片到 IFC 的研究管线，以及独立的参数化建模工具。原有七步流程仍从 run_pipeline.py 启动。

## 三个入口

| 任务 | 输入 → 输出 | 入口 |
| --- | --- | --- |
| 影像重建 | 多视图照片 → 语义点云 → IFC | 下方论文复现管道 |
| 规则建模 | 人工核定尺寸 → .block → 三角网格 → Revit DirectShape | [AutoBlocks Studio](autoblocks/README.md) |
| 照片参数反演 | 局部影像量测 → 支承约束 → 原生 RVT | [Studio](docs/STUDIO-27.md) |

前两条路径以人工复核的尺寸连接。照片重建坐标需要先定标，不能直接将稀疏点云当作米制尺寸。代码块示例不是现场测量结果。高斯外观和联合查看器仍属独立实验，本次发布不包含原始影像和工程数据。

## AutoBIM-Scenes

[照片到原生 RVT：源码、安装与运行](docs/STUDIO-27.md) · [Python 引擎](studio/) · [Revit 工程](revit/)

**研究主线：从多视角原始影像恢复可追溯、可编辑的参数化建筑。** 保留既有窗洞、几何审计与构件验证模块；人工布局只用于合成研究，外部参考模型不输入实景求解器。

[研究总纲与十项缺口](scenes/README.md) · [架构图](scenes/architecture.svg) · [开发进度与运行方法](scenes/PROGRESS.md) · [照片重建入口](scenes/reconstruct.py)

### 新增 · 参数化合成实验

[0.2 立面观测与恢复](scenes/METHODS-02.md) · [0.3 多视角公寓生成与测试](scenes/PROGRESS.md) · [多相机分组](scenes/calibration.py)

## 既有建筑立面窗清单复核

**几何工作台**支持从已标注 LAS/LAZ 和矩形墙面生成可复核的窗模型。安装 `python -m pip install ".[geometry,bim,vision]"` 后运行 `python -m facade.desktop`。[几何研究、实验结果与工作台说明](docs/GEOMETRY.md)

首次使用可从工作台顶部进入「第一次使用」，再在几何模型中选窗、录入已核尺寸并导出清单。[新手练习与对照研究](docs/NOVICE-STUDY.md)

给 BIM 建模员和改造项目复核员的研究原型。目标是在给定复核时间内，优先发现影响清单的漏项和类别错误，并保留可以回看的影像与构件编号。

两条路径独立运行。实景路径把照片中的候选与已有窗构件对应，输出可交互的三维复核页和 IFC4 副本。仿真路径研究多张照片重复同一错误时，哪些格位应交给人工。当前没有把 SAM 评分当作格位概率，也没有自动补窗、现场计量或工时收益结论。

## 快速复现

在仓库根目录使用独立 Python 3.11 环境。命令中的输出目录和结果文件必须尚不存在。

```sh
python -m pip install ".[bim,vision]" "numpy==2.2.4"
python -m unittest discover -s tests
python -m facade benchmark output/bench --scenes 500 --seed 8000 --ifc
python -m facade.audit output/fixed.json
python -m facade.controls output/controls.json
```

仅跑决策实验可安装 `pip install .` 并去掉 `--ifc`。benchmark 输出逐场 CSV、各条件首场 terminal 轨迹及汇总。synthetic.ifc 只展示首个独立场景的示意几何，门窗尺寸为设定值。真实建筑另走下面的路径。

## 实景复核

准备同一局部坐标系的单张 JPEG 贴图、引用该文件名的 IFC4 与候选框。仅支持每个 IfcElement 一个三角网格及对应的 IfcIndexedTriangleTextureMap，不支持任意 Revit 导出物。候选框用原图或其等比缩略图的左上、右下角像素坐标，例如 `{"width":480,"height":360,"boxes":[[12,25,68,80]]}`。提示应要求每个可见整窗一个框，排除空调和背景建筑，对遮挡和门窗混淆保留疑问。模型不会主动找出未提示的窗。

按 [SAM 2 官方项目](https://github.com/facebookresearch/sam2) 安装并下载 SAM 2.1 Hiera Tiny 权重。仅加载可信来源的文件。实测在独立 CPU 环境使用 PyTorch 2.6.0、torchvision 0.21.0。框由视觉助手目视提出，没有在线模型调用。SAM 不负责门窗分类。

```sh
python -m facade.vision texture.jpg output/masks --sam sam2.1_hiera_tiny.pt --boxes boxes.json
python -m facade.reconcile model.ifc texture.jpg output/masks/sam.npz output/review
```

可在第二条命令追加 `--reference front.jpg --links links.json`，手工关联另一视角。links.json 用从 1 起的未匹配候选序号作键，值为该图归一化框，如 `{"3":[0.3,0.4,0.5,0.6]}`。视觉对应不参与匹配或概率更新。可用 `--hide "Element name"` 在初始视图折叠周边构件，全部几何仍留在 IFC。

双击 viewer.html 离线查看，点候选并导出 decisions.json，关闭前未导出的判断会丢失。review.ifc 与 texture.jpg 应放在一起。review.json 记录输入哈希、窗 GlobalId、匹配提示号、IoU 矩阵及未匹配候选。所有现有窗写入 ImageReview 属性，未匹配候选只保留在清单与查看器中。匹配仅代表图像区域重合。

可选的无提示 SegFormer 诊断使用 `python -m facade.vision texture.jpg output/seg --onnx model.onnx`。输入为 512×512 RGB，使用 ImageNet 标准化，要求 ADE20K 150 类 logits。它与 SAM 获得的提示信息不同，不构成精度对比。

## 研究与迁移

- [研究设计、实验结果和现场验证](docs/STUDY.md)
- [策略对比](docs/summary.json) · [同量复核](docs/fixed.json) · [校正方法对照](docs/controls.json)
- [旧管道及原说明](legacy/README.md) 保留 COLMAP、SegFormer、投影投票、聚类和导出脚本。旧项目请先 `cd legacy`，在独立环境配置 paths.json，检查本机路径，再运行 `python run_pipeline.py --help`。根目录旧命令需迁移，旧路径下的本机数据未搬动。

源码与可复现的合成汇总公开在分支中。实景照片、模型、提示框与大权重不随仓库分发。
