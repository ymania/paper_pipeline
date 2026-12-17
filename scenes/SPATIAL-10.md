# Spatial 10｜从跨层候选到原生宿主窗试案

AutoBIM-Blocks/spatial10.py 复用 Pipeline：spatial.observations（源图哈希、立面与视图支持）→ spatial.solve（单列约束）→ spatial.revit（plan.json、trial.tsv）。输入 spatial09/graph.json、校正影像、P0-01G 的标高、相位和窗表。限 F04，固定 32 px/m 和 724 px 高。新运行需空输出目录。

首次横坐标中位数方案因最大偏移超过 200 mm 被拒绝。改为极值中点最小化最大横移，不放宽门槛。宽高用中位数，窗底选最近楼层并共享不低于 150 mm 的试案窗台。检查窗顶、侧边、同层重复、既有窗水平冲突、尺寸差及最大竖移 360 mm。未重新估计楼层，约束非规范验收。

OBS-015/020/024 竖移分别为 +314.1/+226.2/+263.3 mm，水平偏移与来源见 runs/spatial10b/plan.json。Journal/Spatial10/Launch.ps1 从阶段 09 副本创建独立窗型和三个 TRIAL 宿主窗，11 - F04 Trial Windows 视图高亮。各宿主墙净体积减少约 0.566 m³。重开校验标记、宿主、X、窗台、宽高通过，187 窗，保存前无警告。python -m unittest test_spatial10 test_review06 test_semantic test_depth test_engine test_vision：25 项通过。

原件保留，恢复用阶段 09 文件。下一步检验全立面相位和遮挡，不将设计偏移视为测量精度。

源 242457DF531673E3704EBA86D9C33AB23F31EEED2E31716B5D4DB8C6AD04B713

试案 4618DA8865AEE700C7EAE7ED630EECEB0C3E188D32D531BB15899A3B8717F67C
