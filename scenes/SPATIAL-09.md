# AutoBIM-Spatial 09｜独立开口候选到 Revit 剖面

本地 AutoBIM-Blocks：python spatial09.py。对 F04 四幅校正影像做暗区形态学、连通域及矩形度过滤。先在至少三幅图匹配并取框中位数，再读 P0-01G 原始窗表；不以原窗框提示检测。重叠定义为交集除以较小框面积，超过 0.35 视为已有重叠，不代表一对一确认。输出 runs/spatial09/graph.json、review.png、new.tsv。四幅图共用旧平面，不是独立场地验证。

34 个融合框中 32 个在模型高度内，29 个与旧窗重叠。OBS-015/020/024 三处同列候选跨越楼层边界。仍采用 32 px/m 和 2 m 起始偏移的近似配准。需核对标高及楼板，不自动开洞。

Journal/Spatial09：输入上一版副本和 new.tsv，运行 Launch.ps1。新增 10 - F04 Spatial Review，剖面横向与照片相反，按编号对应。仅增加详图线和文字，重开验证三条注释，保留 184 窗；零保存前警告。原文件保留，可直接恢复。

源 F0C4F4D41B29CB31A7C2A123D3CB6847EEED55697E703554D65B9350DB16AF1D

输出 242457DF531673E3704EBA86D9C33AB23F31EEED2E31716B5D4DB8C6AD04B713
