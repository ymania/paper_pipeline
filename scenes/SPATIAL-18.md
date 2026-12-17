# Spatial 18｜富丽敦柱廊参数族

从 Hotel17b 复制生成逻辑，在 Journal/Hotel18b 中执行 powershell -ExecutionPolicy Bypass -File Launch.ps1。沿原七开间增加八根建筑柱和下层平台。柱间距 3.6 m、高 6.4 m、柱径 620 mm 为设计假设，并非影像实测。FH_Height 为类型参数。族内试改至 6600 mm，柱身上端 6000 mm、柱头上端 6600 mm，恢复 6400 mm 后保存。平台和楼板未与此参数锁定。

首轮 Hotel18 以绝对高度作为相对标高偏移，柱顶低 9.61 m；失败文件不交付。Hotel18b 用新标高和零偏移。重开核对 8 根柱的包围盒底面和顶面标高，均与平台顶和楼板底对齐。回归 49 窗宿主、7 个洞口及逐洞穿线检测，零警告，PASS。不是结构受力、节点或全接触面积验证。

旧源 817AAAAAD68505C8C24649AF5BB361D611A800A5ABD6D6BEC78332F3449B8E48
新源 081ED16B8A269E0190495F73808BC0E468D1CEF861C3C0E64E66FE09665FC3BD
RVT 5FD903B013691D912D1E5D1BFB32BC95B3A68CBFBF9A056F505E6951E1B6CC10
RFA DD607B43DED1554995C412196085C22201773A05B4225B0C0E09C1377C8B814E

差异 change.patch，恢复可打开 Hotel17b 原件。
