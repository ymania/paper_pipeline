# Spatial 22｜多视角估计与代码回归

Journal/Twin22。保留 Twin21c 可回退；差异见 derive.patch 和 native.patch。Python 3.11、NumPy、OpenCV，需本机 FUNES 数据路径。运行 python -m unittest test22；PowerShell ./Run22.ps1 -Python <python.exe> 默认只提取，附加 -BuildRvt 才启动本机 Revit 2024，需配置 family.tsv 和模板。每次使用独立目录。

配置 scenes.json 仍需人工给参考图、感兴趣区域、檐线搜索高度或圆半径范围，以及假定米/像素。每组读取 7 张相邻 JPG；SIFT 匹配、RANSAC 局部单应配准、覆盖与一致性筛选。玉皇阁用纵向梯度和左右对称对比度估计檐宽，限定本案例下层不窄于上层。穹顶用圆周对比度峰值。全部分量相对中位数偏差不超过 8%，至少三张且占有效测量过半，否则不生成 TSV。最终分别接纳 3 和 5 张。非三维联合反演，绝对尺度未标定，阈值在本案例调试，尚未独立评估。

Revit 入口检查行序对应的列数、有限正值和檐距。上两层净高按檐距扣除 1.1 m 假设屋面高度，不再统一套用 2.3 m。七项单测通过。两次提取的 TSV 哈希一致；在第二次目录单独执行 Launch.ps1，编译有三个未使用字段警告。重开检查实例与包围盒，不等于构件连接或精度验证。

旧 Native.cs 88A0480547C0422135DD73452989F92ED40B26CFE562115873C9B4A030823761
旧 derive.py 61828BC4F6068B279671DF4B6C1FF07C5A6AB0711069FADF8B1B03E61BCDF2E2
TSV EBBDE74643054FE46FF2C47C69D7A196A8B1E6AEFDFD195AF52DF34A6781921F
