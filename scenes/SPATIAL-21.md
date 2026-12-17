# Spatial 21｜两座新建筑的输入、代码与交付边界

Journal/Twin21c：人工挑选 FUNES 各一张 JPG，derive.py 只读图像，不读模型或位姿。玉皇阁人工选三层左右檐端和高度搜索区，Sobel 纵向梯度峰值确定檐高差，假设 0.03 m/px。初版暗区连通误纳背景，未采用。清真寺人工限定中心和半径范围，360 方向环带亮度差中位数最大处半径 328 px，假设 0.05 m/px。均非测量值。

python derive.py → geometry.tsv → powershell -ExecutionPolicy Bypass -File Launch.ps1 → Revit 2024 API。需原始压缩包、NumPy、OpenCV、本地 Revit 模板，family.tsv 指向本机族样板。另目录重复运行 Python，比较与 Revit 运行输入 SHA256。原始 JPG 哈希见 evidence.json。

NewBlend 失败后改用放样实体 FreeFormElement；穹顶为旋转体。代码生成 13 个常规模型族，挤出族提供 AB_Height，屋面与穹顶非全参数化。比例、进深、柱列、塔位及附属穹顶等为规则假设，不是多视角反演。重开核对 49 和 27 个实例的标记前缀及包围盒，保存前零 Revit 警告，编译有未使用字段警告。未做碰撞、连接或现场精度验收。独立项目，不覆盖旧模型。

富丽敦阶段 20 也非全自动：hotel15.py 人工四角、假设开间，Hotel20/Native.cs 按规则补全侧后墙。Grounding DINO 等外部权重用于此前阶段，不属于本项目自训。
