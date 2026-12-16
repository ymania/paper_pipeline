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
- 深圳上沙：[FUNES 原始数据来源](https://github.com/Funes-World/open-3d-architecture-dataset)，CC BY-NC 4.0。184 张原始照片逐帧解码和哈希核验通过；独立重建结果见下方更新。不要将发布方提供的相机位姿或网格混入独立求解。
- 下一阶段：核验重投影、观测覆盖和独立尺度，选取证据充分的单栋立面，连接参数程序和 Revit 重开验证。缺乏观测的内部空间标为未知。

架构图生成：在 scenes 目录运行 python3 diagram.py。研究方向变更需同步更新总纲、阶段状态和验收依据。

## 0.2–0.3 更新 · 合成与实景分开验证

[立面方法和消融](METHODS-02.md) · [三维生成器](building.py) · [几何核验](check_building.py)

深圳上沙独立 SfM 已完成：184/184 注册，147621 个点、773047 次观测。尚无外业控制点。重建入口默认按 EXIF 分组；不要误把按文件名交替指定两个组的接口测试当作真实双设备验证。二维立面和三维建筑是独立实验，不是实景自动建模结果。

### 复现六层公寓原型

在 scenes 目录运行（输出目录必须不存在）：

~~~bash
python -m pip install numpy opencv-python-headless
python building.py tower --views 8
python check_building.py tower
~~~

可加 --config 指定 JSON，如 {"floors":8,"cols":7,"side":4,"bay":3.6,"rise":3.2,"width":2.1,"height":1.7,"sill":0.85}。单位米，正面沿 X、进深 Y、Z 向上。OBJ 和 MTL 一起导入；参数和依赖关系在 scene.json 中，OBJ 本身不是可编辑 BIM。host 记录生成依赖，不代表软件已验证的结构支承。

相机使用 Xcam=R(X−C)，像素中心偏移 0.5。PNG 为示意色，NPZ 为轴向深度、世界法线、语义及实例；背景为零。默认 139 个对象，其中 134 个在八视角中有可见像素。校验覆盖全部像素的标签对应、每隔 97 个前景像素抽样反投影，并重建加宽 100 mm 的版本，核对窗宽和非墙非窗对象。没有推断室内布局、执行结构验算或测试本例在 Revit 内的联动。
