# AutoBIM Studio 0.50｜本机演示

双击 AutoBIM-Studio.exe，进入右侧「3D 实验室」。左侧生成与验证流程见 Desktop49.md。首次启动需解包，输出按时间存入 Documents/AutoBIM Studio/Runs。

1. 高斯前后对比：内置富丽敦酒店留出视角与 64 步训练结果。高斯点视图展示中心颜色，不是自由视角实时高斯光栅化。
2. 酒店照片重建：从内置三张缩小照片取首尾两张，或自选同尺寸重叠双图。SIFT、比值过滤、本质矩阵、位姿恢复、三角化、双视图重投影过滤，输出 relative.ply 与 pair.npz。焦距近似为宽度的 0.85 倍，无绝对尺度。点少或变形时检查基线、镜头和匹配。拖动旋转，滚轮缩放。
3. 建筑三维：根据当前 JSON 编译墙及门窗轮廓。不是读取 RVT，也不从稀疏点直接生成建筑。
4. 训练窗分割：用 F04 校正图与既有共识掩码训练 9-16-8-1 像素分类网络。输入是原色与两级局部均值，输出 network.xml、预测布尔数组和青色叠图。第 9 视图参与共识掩码，不可作为独立测试。
5. 本机 GPU 训练：调用工作区 research/splatlab/train.py、paper-reproduction/.venv、Journal/Study31/gpu 和本机 Pictures/bimdata/FUNES/fullerton-hotel.zip。四邻图优化，0121 为渲染评估视图，共用已有稀疏重建。不要将单视图 PSNR 解释为 BIM 精度。移动单文件后仍可演示内置结果，但不能脱离这些依赖重新训练。

构建沿用 Desktop49.md 的环境，另需 output/hotel50 内的三张 JPG、before.png、after.png、scene.npz、stats.json，执行 Build-Desktop50.ps1。验证命令：AutoBIM-Studio.exe --smoke-test 新目录 --gpu。仅限本机演示，原始授权未核实前不要分发内嵌数据的 EXE。

验收：冻结版进程返回 0；双图 298 个点，窗分割训练生成预测，64 步高斯从 11716 增至 13474，留出视图 13.49 → 17.13 dB；旧版六模板、通行与阻断、58 窗回读记录、10 候选回归通过。未在本次验收中启动 Revit。酒店训练与深圳审计分开，不能混作一条端到端重建实验。
