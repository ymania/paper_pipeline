# Spatial 11｜F04 平面扫描 MVS 与原生窗证据

本地 AutoBIM-Blocks/mvs11.py：python mvs11.py 在新目录 runs/mvs11 执行 mvs.f04 和 spatial.evidence。四张原片核哈希后复用 SfM 相机，沿朝向首相机的法线从 -0.8 到 +0.8 近似米每 0.1 扫描，六对影像 13×13 局部归一化相关取中位数。排除低纹理、搜索端点、相关不超过 0.68 和远峰差不超过 0.035 的像素。mvs.npz 存偏移、峰值及法向。并非全场景稠密重建。

在 SAM 2 掩膜内汇总。有效覆盖不足 35%、掩膜不稳定或单目记录不足两张均为 LOW；其余若中位偏移绝对值超过 0.3 m 或至少两条单目残差超过各自帧标定中位误差两倍，记 CHECK，否则 SUPPORT。三路共用影像，不是独立真值。52 LOW、2 CHECK、4 SUPPORT。大部分证据不足，下一步增加有基线差异的照片并分开评估窗框和玻璃，不放宽阈值。

Journal/Spatial11/Launch.ps1：在上阶段副本使用 evidence.tsv，由 UID 和标记核对 58 个正面窗；在实例注释追加结果并创建 12 - F04 MVS Evidence。保存前零警告，重开 187 窗，58 条注释核对通过，几何未动。仅标注原始正立面窗。28 项测试通过，新增低纹理、曝光、歧义峰测试。

原件 4618DA8865AEE700C7EAE7ED630EECEB0C3E188D32D531BB15899A3B8717F67C（保留，可直接恢复）

输出 21C39B2AA634FF7F7D5463A6C3EEB906F1ADC16274CCF0B9CB2F9FD6D9E5B64D
