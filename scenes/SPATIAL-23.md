# 阶段 23｜将构件规则与 Revit 写入分开

旧版用两行数字的位置判断建筑。新版 derive.py 按配置读取照片并逐场景重置随机种子，engine.py 把量测结果和规则编译成 AB23 指令，Native.cs 按场景分组，先建族再放实例，不再识别建筑名、屋檐或穹顶。场景 ID 为字母开头的 ASCII 字母、数字及下划线，忽略大小写判重。

- DEF：场景内的构件键、宽深高（米）、顶底比例、圆形标志。圆形深度填零。
- PUT：构件键、XYZ（米）、RGB 十六进制色值。每条指令前缀都是 AB23、场景 ID、操作名，字段用制表符分隔。
- 多檐规则根据 bands 长度决定层数，posts_per_side 控制每侧柱数。构件比例、塔位和配色仍为规则假设，照片区域和比例尺仍由配置指定。

## 验证记录

在 Twin23 依次运行 python derive.py reverse --config reverse.json 和 python derive.py single --config single.json。两组各 7 张照片，改名并反序后，TestA 穹顶采纳 5 张、半径试值 16.40 m；TestB 多檐采纳 3 张、宽度试值 17.52、18、20.58 m，间隔 2.52、3.06 m。与 Twin22/run5 的试值相同。单组 TestA 的指令逐行一致。两组分别输出 27、49 条放置指令，并非检测到的构件数。

python -m unittest test22 test23 通过 10 项，含双层四柱配置、错误输入和实际输出回放。Revit 2024 API 编译通过。尚未执行本版 RVT 写入、重开及参数编辑测试。恢复时直接使用未改动的 Twin22，两个版本的输入格式不可混用。
