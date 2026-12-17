# Spatial 15｜富丽敦酒店招牌下窗带原生试模

AutoBIM-Blocks/hotel15.py：0121 原片人工选四角透视校正，读取阶段 14 Grounding DINO 框，按校正后横坐标 55 px 去重。7 组中 G05–07 关联三视角轨迹 2、1、3，余下只见单图检测。未读取附带模型。假设开间 3.6 m，等距排列；各组按校正图示意五竖窗加一横窗，不等于识别了 42 个独立实窗。输出 rect15.jpg、plan15.json、groups.tsv。

Journal/Hotel15b 使用更新后的 groups.tsv 和 Launch.ps1，从模板新建 Revit 2024 文件。首轮 Hotel15 竖向装饰与横带重叠出现 16 个警告，取消后将竖向装饰限定到横带间重建。装饰用短墙示意。保存前 0 警告，重开 42 个唯一标记及宿主核验通过。仅为局部立面，不是完整酒店、实测尺寸或结构模型。下一步核验尺度、窗型与转角。

Fullerton-Facade.rvt SHA256 D813EAB9339B4AD808176899A9A8F6FF3A9C4049C8A7AE6B1B37A2AFA63DDB83
