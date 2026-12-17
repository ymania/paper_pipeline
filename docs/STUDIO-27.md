# 阶段 27｜AutoBIM Studio 源码整合

从 research/autobim-scenes 分支仓库根目录运行，不依赖历史 Twin 目录。旧 scenes 和 facade 保留。不要把用户影像、RVT、族模板、Autodesk DLL 或本地配置加入版本库。

## 最小复现（Python 3.11）

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r studio/requirements.txt
    python -m unittest discover -s studio/tests -v
    python -m studio --help

CI 只运行无外部数据的测试，不启动 Revit。要从真实照片生成指令，准备有权使用的 FUNES 影像包。每个 ZIP 位于照片根目录下，命名为 <archive>.zip，包内路径为 <archive>/images/<anchor>，具体文件名见 studio/scenes.json。每组使用锚点和相邻照片，必须至少有三张有效观测。更换建筑需调整配置中的方法、测量区域和尺度。

    ./Run-Studio.ps1 -Photos D:\FUNES

studio/vision.py 负责 SIFT 配准与局部量测，solver.py 联合求解，blocks.py 编译 AB23，topology.py 推断支承。输出在 output 下新建目录中的 evidence.json、program.tsv、links.tsv。也可运行 python -m studio 新目录 --root 照片根目录 --solver median 对照。当前支持多檐和穹顶两类规则，并非任意建筑自动识别；结果尺寸依赖假定比例。

## Revit 2024（Windows）

关闭其他 Revit 启动任务。需本机 Revit、建筑项目模板、兼容公制家具系统族模板。示例路径请替换。仅在审查源码后运行；启动器在任务期间临时注册应用插件，启动 Revit 后注意加载确认窗口。

    ./Run-Studio.ps1 -Photos D:\FUNES -BuildRvt -Revit "D:\Revit 2024\Revit.exe" -Template D:\Templates\DefaultCHSCHS.rte -FamilyTemplate D:\Templates\公制家具系统.rft

启动器使用 csc 编译。独立工程可另用 MSBuild revit/AutoBIM.csproj /p:RevitDir="D:\Revit 2024" 构建（.NET Framework 4.8 Developer Pack）。不要把独立 DLL 直接注册为常驻插件；它依赖本批次的 TSV 及模板。查看 Check-* 下的 result.txt 与 *_Linked.rvt。入口自动调用 audit_types 和 audit_motion，分别复核同类型编辑和跨族标高变化。手动复核：

    python -m studio.audit_types 检查目录
    python -m studio.audit_motion 检查目录

本轮迁移的是阶段 26 主链，不包括所有历史试验。版本验证区分无数据测试、真实照片回放、旧 Revit 日志复核与全新 Revit 运行。回退时可直接使用未修改的本地 Twin26。

## 本轮本地验证

从 Git 索引导出独立目录，使用现有 Python 环境通过 15 项无数据测试。两组真实照片重跑的 evidence.json、program.tsv、links.tsv 与 Twin26 的 SHA-256 分别一致。独立工程编译生成 Native.dll；本机缺少 .NET Framework 4.8 目标包，MSBuild 提示 MSB3644 并回退到本机程序集。阶段 26 旧日志重审得到 11 个类型、64 个响应实例、387 次对照，跨族 110 次移动、167 次静止。本轮未重新启动 Revit。
