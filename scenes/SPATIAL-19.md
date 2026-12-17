# Spatial 19｜富丽敦酒店局部立面：柱廊与入口试案

## 图注与用途

1. 01-Overview.png：Revit 局部轴测。上层七窗组来自影像辅助布局，分格和米制尺度为假设。
2. 02-Elevation.png：Revit 正投影视图，展示上下开间与柱列关系，不是实测立面图。
3. 03-Entry.png：入口剖切近景。后墙、转角、两个门实例、25 扇新增窗及装饰带均为设计补全，非自动识别结果。
4. 04-Previous.png：阶段 18，供对照；视角不同，不作像素误差比较。
5. 05-PhotoTracks.jpg：FUNES fullerton-hotel DJI_20240805163216_0121_D.JPG 的三视角轨迹标注预览。发表前核对原数据授权与署名。
6. 06-Rectified.jpg：同一影像上层窗带人工选四角校正图。仅用于说明上层布局来源，不支持入口真实性。

## 核验与复现

Journal/Hotel19 从阶段 18 生成器副本扩展，保留前版。在空目录复制 Native.cs、Native.addin、Launch.ps1 和两个 TSV，运行 powershell -ExecutionPolicy Bypass -File Launch.ps1。Revit 2024 重开后导出前三图。共 74 窗、2 门，核验柱廊后墙 27 个门窗的宿主及插入高度，回归 8 柱、7 个屋面洞口，保存前零警告。未验全楼尺度、连接或结构性能。恢复用 Hotel18b。差异 change.patch。

RVT SHA256 5810571E35F69BE58FFF8918D93031F92E4E1CE55013DFD1984AFB1373F6B59E
