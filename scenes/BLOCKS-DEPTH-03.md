# 深圳立面：单目深度与稀疏几何对齐（03）

本地 AutoBIM-Blocks：运行 python fetch_depth.py 后执行 python depth_demo.py runs/new03（新目录，依赖深圳原片、S01 数据库和 s02/bim-ir.json）。权重来源 https://huggingface.co/onnx-community/depth-anything-v2-small ，SHA256 fcf51f1b230362b28690bb9d1809bf0431f29cad20534e3f589bd7285547f20d。

原片 → Depth Anything V2 Small → 按照片拟合 1/Z = aD+b → 立面候选重投影 → depth-report.json。选取轨迹长度至少 4 的 SfM 点，点号模 5 为零的观测留出，其余用四轮残差筛选最小二乘。仅当留出中位绝对误差低于训练深度中位数常量基线，才在候选框中心区域采样 7×7 点。

29 张照片，21665 次留出观测，29 张均优于常量基线。逐图绝对误差中位数再取中位数：11.59 → 3.05 米；逐图 P90 再取中位数仍有 31.65 米。277 个候选得到 902 条视图记录，不等同于确认 277 个构件。尺度沿用 SfM 近似值，留出集参与筛选，不是独立实测。

下一步：跨视图检查遮挡和深度残差，先检验候选排序，不直接改写 Revit 尺寸。推理后补充非有限输入检查，15 项单测通过。
