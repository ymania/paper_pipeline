# Spatial 13｜可调设备族与结构描述接口

从阶段 11 的 source.rvt 副本复用阶段 12 的六处 ac.tsv 定位，非覆盖升级。Journal/Spatial13/Launch.ps1 生成 AC-Flex.rfa 与 F04-Flex.rvt。类型参数 AB_Depth 控制机身末端和风扇起点，AB_FanEnd = AB_Depth + 20 mm。事务内 340 改 350 mm 后读实体偏移 350、350、370 mm，恢复 340 后保存。宽高仍固定。重开六台设备类别及 X/Z 验证通过，保存前零警告。

AutoBIM-Blocks/spatiallm13.py 接收 scene.tsv 路径。参考 https://github.com/manycore-research/SpatialLM/blob/main/code_template.txt 输出米制 scene.txt 和 UID 映射 scene.json。自有解析器回读 32 墙、187 窗、1 门、6 个设备轴对齐包围盒。仅支持墙先于门窗的文本子集，非训练量化编码，未运行官方模型或验证官方解析器，不含楼板。下阶段用真实推理输出对照。

源 21C39B2AA634FF7F7D5463A6C3EEB906F1ADC16274CCF0B9CB2F9FD6D9E5B64D（保留）

RVT BF55BB897CE87AE5564E5623D8A4DA7A1ADB9F4F234E4D679DC4AE2BBDAD6054

RFA CCC3022A49D0CC1B4E9BD3136C9AC6071FD69410D14DF5504BD62FAD133A8F41
