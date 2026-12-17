# 10 | 影像证据和构件索引

依赖 Python 3、NumPy。输入为本地存档，不随源码发布。输出目录须不存在。

    python evidence10.py RUNS V5_CHECK NEW_FOLDER
    python verify10.py NEW_FOLDER
    python -m unittest test_evidence10

RUNS 包含 s01_bundle（manifest、cameras、points、observations）、audit（scene.npz、scale.json、patch.csv）、district08/{dev,holdout}/scene.json。V5_CHECK 含 walls.tsv、readback.tsv。索引按 project 与 id 联合标识对象。objects.origin 区分设计输入、历史回读、合成对象及候选拟合；edges 为子项至关联对象。V5 使用 mark，不是 Revit UniqueId。不同项目之间不做实体对应。

s01 近似局部坐标为 scale × (原始 SfM 行向量 − origin) @ rotation_row。相机仍在原始 SfM 坐标；verify10 逆变换后按 SIMPLE_RADIAL 投影。trace 是工作分辨率下的观测像素，不是原片像素。sources 保存输入 SHA256；三份 SfM 导出与清单比对，不重新读取原始照片。

    SELECT name,count(*) AS n FROM trace WHERE project='s01' AND object='patch01' GROUP BY name ORDER BY n DESC;

本次 184 个相机，147621 点，773047 条观测。全量重算均值 0.458420 px、P95 1.315069 px，属于重建内部一致性，不是独立实测精度。已有候选的 335 个点拟合平面，关联 47 张图的 2922 条观测。未从零发现墙体，未确定墙边界、开窗或精确米制尺寸。index.html 仅显示投影与残差，非实景图。

历史 V5 的 1515 份墙输入和 1760 份窗回读通过宿主引用检查，不代表从深圳照片生成。下一步以分离的建模和核查视角做立面提取，核验尺度后再接原生生成器。
