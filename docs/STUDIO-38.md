# 38｜参数化建筑、空间规划与状态模拟联合演示

运行环境为 Windows、Python 3.11、微软雅黑、studio/requirements.txt 加 Pillow、imageio-ffmpeg。仓库根目录：

    python -m studio.feedback output/demo38
    ./Run-DSL.ps1 -Config output/demo38/selected.json -BuildRvt -Revit D:\Revit2024\Revit.exe -Template D:\Templates\DefaultCHSCHS.rte

将本批次 Check 目录导出的 Preview JPG 复制为 output/demo38/revit.jpg，确认 result.txt 为 PASS，再运行 python -m studio.demo_video output/demo38。影片为本次固定案例的中文无声演示，首段为程序绘制的生成示意，规划动画读取 trace.json，末段为真实 Revit 导出图。片中标题和结论针对本批次，不可直接套用其他案例。路径播放时间不对应物理速度。

以阶段36办公楼为基础，每层增加两面隔墙。首层起点在门外1.5米，目标(9,14)米。使用四邻接 A*，按圆形机器人半径和半格余量检查净距。门洞始终按比例遮挡50%，不是固定宽度障碍物。扫描1.20至1.50米，步长0.05米。对每档重新编译设计并在5和2.5厘米网格上模拟两种直径。大机器人在1.30、1.35米时仅细网格通过，1.40米为两网格、两机器人均可达的首个候选，非连续最优值或建筑规范。选中方案的半堵路径长27.30和27.10米（直径0.60米）。全堵仍失败，说明存在不可由加宽解决的状态。

Check-20261218-111315 用 selected.tsv 在 Revit 2024 生成、重开并检查，24面墙、71窗、1门、4块楼板、1屋顶，保存前零警告。此为几何世界模型和设计输入的闭环，不是实机或学习型世界模型，也不是从 RVT 反向提取导航网格。
