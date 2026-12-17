# F04｜原生 Revit 展示副本与阶段 07–12 进度

本地 Journal/Show07/Check-20261217-134613/F04-Show.rvt。打开 07 - F04 DESIGN 和 08 - F04 REAR DESIGN。Front.png、Rear.png 均由重开后的 Revit 2024 直接导出。原件在 P0-01G，恢复时重新复制原件，无需覆盖。

- 07–08：保留 F04 照片开口候选；未完成遮挡核对、实例识别，不将设计补窗算作识别成果。
- 09–10：按标高及宿主轴线等分侧后窗，使用共享 DESIGN-1500x1600 窗型。仅设计规则，非联合反演。新增构件标记 DESIGN-。
- 11：在源文件副本用 Native.cs 添加宿主窗、入口、女儿墙、遮阳板、雨棚和平台。板件使用 Floor，原顶板仍非屋顶族，连接与结构支撑未验证。
- 12：powershell -ExecutionPolicy Bypass -File Launch.ps1 在全新目录运行，保存前零警告；重开核对 32 墙、17 板、184 窗，双视图导出 PASS。未完成跨楼编辑验证。

源 SHA256 E6E00C57FF443C85642EEFE84E2E0A2B27B5E03296467C91F1070CA7BEE90F82

展示版 SHA256 121FD992B98C9BBD1322E92B7A378210614BF736CBEAA269E46CF5146BB4EDCF
