# Spatial 20｜富丽敦局部建筑体量试案

01 轴测、02 正投影、03 入口、04 背面、05 剖切均由 Revit 重开后导出。06 阶段 19 的对照图。07 来源 FUNES fullerton-hotel 的 0121 影像标注预览，仅支持局部窗带分析，公开前复核授权。

按 12.6 m 后墙轴距设计，三层两侧与背面共 9 段墙、45 个新增宿主窗，平台与中间层板延伸，新增上层板及平顶板。进深、柱廊、侧后窗和分层均为设计假设。非整栋实测；没有室内分隔、楼梯、设备及结构验算。

Journal/Hotel20：从 Hotel19 复制生成代码，在空目录放入 Native.cs、Launch.ps1、Native.addin 与两份 TSV，powershell -ExecutionPolicy Bypass -File Launch.ps1。重开验证 119 窗、柱廊入口 2 门、侧后窗宿主与插入高度、8 柱和 7 个坡面洞口；4 块板各 9 点穿线校验通过，不能代替全边界检查。保存前零警告。差异 change.patch。原件保留在 Hotel19。

旧源 72E4F9DF56083BAC252D4A3B3E48FF340047D900048F4BC7CD6D69208C0987BC
新源 063A57D68D45461A3B5FA65805B3BBB165CA37875E636F0793D61C1050918888
RVT 40DF1D7DD0026AA8C59F29309206C555D9AA6FBE72C000914AB960C302CA757C
