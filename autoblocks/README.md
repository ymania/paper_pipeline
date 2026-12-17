# AutoBlocks Studio · Revit 2024 原型

在仓库根目录执行以下命令。只测试网格算法时，Python 3.10+ 标准库即可。

    python autoblocks/editor/test.py
    python autoblocks/editor/engine.py autoblocks/editor/Building.block example.bin

第二条命令写入网格中间文件：小端 int32 顶点数与三角面数，随后为 float64 XYZ 坐标及 int32 三角面索引。

## 从测量到代码块

先在已定标的 IFC 或现场核定宽度、进深、层高和开间数，再将数值录入 Building.block。例如：

    Building(floors=4, bays=5, width=3*4, depth=8, floor_height=3.6, roof_rise=1.5)

尺寸单位米。x、y、z 表示项目坐标偏移；A、B、C 为 -0.5 至 1 的无量纲形变系数。支持 Building、Statue、Bust、Sculpture 单个调用，参数名与默认值见 models.json，算法见 blocks.py。不能执行任意 Python。

## Windows / Revit 试用

在仓库根目录打开 PowerShell，按本机路径设置变量。使用空白测试项目，关闭 Revit 后再运行：

    python -m venv .venv
    $env:REVIT2024_DIR = 'C:\Program Files\Autodesk\Revit 2024'
    cd autoblocks/editor
    ./compile.ps1
    ./start.ps1

启动脚本临时注册外部命令，退出 Revit 后清理清单。仅加载自己编译并核对过的 DLL。在附加模块 → 外部工具中打开 AutoBlocks Studio。无选择时新建；仅选择一个由本命令生成且未固定的模型时更新。更新按代码坐标重建，不保留手动移动或旋转。建筑窗位仅用凸片表示，不是窗族。

Python 测试覆盖四个模板、A 参数变化与复位、八项非法输入。此编辑器与属性面板动态更新器不同，Revit 内的新建、更新及撤销仍待验收。
