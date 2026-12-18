# 32｜富丽敦局部 GPU 高斯实验和酒店原生尺寸链

## 开发要求与现状

1. GPU 高斯：已测各向异性、位置、颜色、不透明度更新及增密剪枝，当前是混合计算的局部实现，不是全楼训练。
2. 高斯语义：已实现同实例掩码的跨视图投票和遮挡筛选。尚无自动分类器或真实酒店实例掩码验证。
3. 参数反演：实例 PCA 主轴和分位范围仅通过合成平面测试。仍需墙面约束、柱网拟合、门窗分类和尺度校准。
4. 尺寸：酒店墙轴总尺寸、背窗中心距和两段标高差已重开回读。独立柱网轴号、门宽及窗净宽尺寸链未完成。
5. 制图：自动楼层平面和剖面，保留已有三维正投影视图；仍需标准立面图、图纸排版和标注避让。
6. 参数联动：保留窗型加宽、宿主墙洞口更新、回滚及原 Studio 参数联动。新增尺寸是关联标注，不是任意反向驱动。酒店暂未由高斯自动生成。

## 复现 GPU 实验

Python 3.11，CUDA 设备，根目录执行。使用本地有权使用的 FUNES fullerton-hotel.zip，将其中的 fullerton-hotel/sparse/0 解压到 data 下。输出目录需不存在。

    python -m pip install -r splatlab/requirements.txt
    python -m splatlab.check
    python -m splatlab.train data/fullerton-hotel/sparse/0 data/fullerton-hotel.zip DJI_20240805163216_0121_D.JPG output/adaptive --steps 480
    python -m splatlab.train data/fullerton-hotel/sparse/0 data/fullerton-hotel.zip DJI_20240805163216_0121_D.JPG output/fixed --steps 480 --fixed-count

取相邻八帧轨迹点，官方 COLMAP 姿态和初始颜色；没有使用官方 OBJ 或 PLY。协方差用自由矩阵 B Bᵀ，数值相机雅可比投影，中心求导时固定雅可比。CPU 排序、16×16 分块及 Adam；Warp CUDA 前向透明度合成、平方损失反传。每 32 步分裂高屏幕梯度点，沿最长因子列偏移并缩小，剔除低透明度点，分裂总量受 6 万预算限制。投影协方差迹超过 800 px² 的近大点不绘制。零阶球谐，无高阶视角颜色。check 通过 9 个导数有限差分、遮挡、包围盒和证据不足拒判检查。

| 同一目标视角 640×360 | 高斯数 | 全图 PSNR | alpha>0.5 占比 |
|---|---:|---:|---:|
| 初始化 | 17717 | 12.09 dB | 60.67% |
| 固定数量 480 步 | 17717 | 20.35 dB | 84.65% |
| 增密及剪枝 480 步 | 60000 | 21.58 dB | 89.58% |

RTX 5070 Laptop，单次比较。0121 不参与颜色损失，官方稀疏几何与初值可能已含该图，非独立测试。全图黑底 RGB，不与阶段31的掩码 PSNR 横比。点数和显存不同，不能证明等预算优势。PLY 为高斯属性而非三角网格。未观察区域仍有空洞。

## 语义接口

    python -m splatlab.instances output/adaptive/scene.npz data/fullerton-hotel/sparse/0 masks output/parts

masks 下放与照片同名去扩展名的单通道 PNG 及 classes.json（如 {"1":"window"}）。跨帧共用实例 ID，0 未知。中心深度近似遮挡，至少两票并超过非零票半数才赋值，至少12点输出实例范围。单位为场景单位，不能直接当米。

## Revit 2024

复制 splatlab/hotel 中的文件和 revit/Launch.ps1 到新目录，创建 UTF-8 单行 family.tsv 指向本机公制家具系统 RFT。运行 Launch.ps1 指定 -Revit 和 -Template（建筑 RTE，含可用门窗）。生成任务会临时注册插件并启动 Revit。不要直接安装为常驻插件。

批次 Check-20261218-103457 采用 Hotel30 的设计参数，重开总宽 25200、进深 15600、背窗两端 1575、中间七段 3150、标高差 6560 与 3050 mm。128 窗，7 个屋面洞口，保存前 0 警告。不要把假定尺寸当实测。保留原 Study31 以便回退。
