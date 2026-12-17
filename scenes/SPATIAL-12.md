# Spatial 12｜文字检测、实例分割与原生设备族

AutoBIM-Blocks：依次运行 python fetch12.py、python dino12.py、python ac12.py。检测器 onnx-community/grounding-dino-tiny-ONNX，量化权重 SHA256 70bf2d3310d1ae73769c96a71e00cbf2861eb33a1f4d97d84a108a7bf02c03c9。使用 air conditioner 文本，不用已有窗框。四幅正射校正图，NMS 0.45，分数至少 0.5，再按本场景像素尺度和宽高比过滤。SAM 2.1 Tiny 框提示，掩膜与框交集除以较大面积至少 0.48；中心相距小于 8 px，至少三视图。7 处候选中 AC-04 遮挡，目视复核后暂不写入。低处另有漏检。不是类别精度评估。

Journal/Spatial12/Launch.ps1 使用阶段 11 副本，输入去除 AC-04 后的 ac.tsv。Native.cs 生成机械设备族 Spatial-AC.rfa 和六个 TRIAL 实例。中心按 F04 近似尺度投影，使用统一 820×640 mm 外形、340 mm 机身深度及风扇示意，背面距墙轴 170 mm，均为示意。非墙宿主，未做支架、管路、碰撞验证或尺寸族参数约束。保存前零警告，重开检查六个标记、机械设备类别与 X/Z，导出 13 - F04 AC 视图。原件保留可恢复。

源 21C39B2AA634FF7F7D5463A6C3EEB906F1ADC16274CCF0B9CB2F9FD6D9E5B64D

RVT CEC7345E14C552C3BF89AD44EE46881EBEAA7CFA85CDB7B22C5C312607AA6C0A

RFA 88EF04F229BFE73BB869540FD70521E2ADBEFE19A764ECD15506C0B99BF4E570
