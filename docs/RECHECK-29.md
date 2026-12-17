# 阶段 29 复测｜20c0b37，Revit 2024 批次 20261217-224723

从开发分支重新运行 Run-Studio.ps1 -BuildRvt（按 STUDIO-27.md 指定本机照片、模板及 Revit）。使用 python -m studio 新目录 --solver median 重跑相同照片。两次逐视图记录一致。联合求解版 evidence.json、program.tsv、links.tsv、grid.tsv 与上次阶段 29 运行逐字节相同。

## 图像观测

| 场景 | 采纳 | 中位数 MAE / RMSE（px） | 联合求解 MAE / RMSE（px） |
| --- | --- | --- | --- |
| 玉皇阁 | 3/7 | 4.800 / 9.338 | 4.866 / 9.251 |
| 塞利米耶 | 5/7 | 1.000 / 1.342 | 1.120 / 1.200 |

将各方法 trial_m 除以同一假定比例尺得到共享像素参数，逐项减去采纳观测，对所有残差取绝对值均值及均方根。此比较不应用逐视图尺度，不是求解器内部目标或独立真值误差。玉皇阁同时包含三条檐宽和两段间隔，清真寺仅含穹顶半径，不能跨场景比较精度。三张因宽度先验、一张因檐宽不可靠被拒；清真寺各一张因覆盖不足和配准弱被拒。仅凭本次观测不能声称联合求解全面优于中位数。玉皇阁恰好达到最低三视图门槛。

## 工程复核

两模型回读 49+27 个通用模型实例，插入点最大偏差 0 mm（相对写入指令）。11 种类型加高测试，64 个实例响应，387 次对照。原生竖向测试 110 次移动、167 次静止；仅玉皇阁横向缩跨测试 36 次移动、111 次静止，均通过。编辑后回滚。不是 76 个独立视觉检测，也不验证施工精度。

## 其他实验

python -m unittest discover -s 分别指定 studio/tests、tests、scenes，通过 21、14、24 项。python -m facade benchmark 新目录 --scenes 5 --ifc 的 matched 平均 loss：entropy 3.4、risk 4.2、random 7.6；shared_error：entropy 13.8、risk 10.0、random 13.0。五场景仅作运行检查，不作统计显著性结论。IfcOpenShell 重开 synthetic.ifc 为 IFC4，20 个 IfcWindow。环境缺 bpy、mathutils，两个可选 API 不可用，不影响此次导出。
