# 开发记录与复现入口

2026-12-16 · P0.1。先从影像独立重建，再做构件推断和参数编辑。此分支不包含数据集、原片、训练权重、运行缓存或 RVT。图中“模块已有”包括历史独立实验，不等同于本仓库已经交付完整平台。下载 architecture.html 可离线缩放。

## 从零开始

在 Linux / WSL、Python 3 下，从仓库根目录执行：

~~~bash
python3 -m pip install pycolmap==4.2.1 Pillow numpy
python3 scenes/reconstruct.py --photos /path/to/images --out /path/to/new_run --edge 1800 --threads 8
~~~

输出目录必须不存在。仅输入同一相机内参、方向一致、存在重叠的 JPEG。先缩放工作图，再独立提取与匹配特征、增量求解、导出。真实图像较多时全配对耗时较长。检查 bundle/manifest.json 的 registered、unregistered、points、observations 和导出哈希。相机坐标为 Xcam=R@X+t，不能直接解释为米。掩码可选，缺失不等于背景。

- 校园：历史独立试验 29/29 张注册、16556 个稀疏点，不能外推到其他场地。
- 深圳上沙：[FUNES 原始数据来源](https://github.com/Funes-World/open-3d-architecture-dataset)，CC BY-NC 4.0。184 张原始照片逐帧解码和哈希核验通过；已启动独立重建，未验收最终注册结果。不要将发布方提供的相机位姿或网格混入独立求解。
- 下一阶段：核验重投影、观测覆盖和独立尺度，选取证据充分的单栋立面，连接参数程序和 Revit 重开验证。缺乏观测的内部空间标为未知。

架构图生成：在 scenes 目录运行 python3 diagram.py。研究方向变更需同步更新总纲、阶段状态和验收依据。
