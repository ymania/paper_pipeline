# AutoBIM-Blocks 0.1｜Python 视觉代码块首轮记录

当前仅开发 Python API。引擎和示例在本机 AutoBIM-Blocks，仓库只记录实验。Python 3.11+，依赖 numpy、scipy、opencv-python。运行位置为引擎根目录：

    python -m unittest test_engine
    python replay.py
    python shenzhen.py runs/new01

前两条可用本地交付包独立运行。replay 从打包的候选重算 IR，并独立核对已有窗参数表与回读。第三条依赖本机原片、SfM 证据库和历史工程，禁止复用已存在的输出目录。

## 调用与扩展

    from pathlib import Path
    from autobim import Pipeline, block

    @block("pending", ("ir",))
    def pending(project, data):
        return [k for k,q in data["objects"].items() if q["state"]!="candidate"]

    root = Path("..")
    p = Pipeline(photos=root/"Journal/Flight/input/Shenzhen/archives/Shangsha Urban Village/images",
                 runs=root/"AutoBIM-Scenes/runs", output=Path("runs/pending01"))
    print(p.run("pending"))

内置依赖：photos → planes → regions → stacks → ir → f04 → readback。run 默认停在 ir，不需要 Revit。f04 与 readback 要传历史工程检查目录，详见 shenzhen.py。同步执行，每个依赖每次运行仅计算一次。run.json 记录耗时与异常。尚未实现跨运行缓存、并行调度或通用静态类型检查。

## 审核记录

- recover11、regions11、stacks11 三个脚本与原版 SHA256 一致。前三者分别复用 PCA 与投影、候选检测、重复排列。旧版按顺序编号；关联历史 F04 前额外核验立面、框坐标和原片集合。候选框变化时停止绑定，不自动迁移 ID。
- reconstruct.py 在模块顶层解析命令行；旧 prepare.py 在导入时写 TSV 和 C#；不直接导入。原始几何沿用 audit/scene.npz 及 evidence10/index.sqlite，未重新执行 SfM。旧接口写固定文件的行为被限制到新目录。
- 深圳 S02：核验 184 个原片哈希，重提 8 个面，29 张原片提供 32 个校正视图。277 个区域与历史 JSON 逐项相同。201 个保留，73 个视角不足，3 个冲突。12 组重复列基于筛选前候选，不是真实楼层标签。
- F04 复用历史假设与模板，58 条候选计划和已存 Revit 回读对比通过，核对标记、宿主、宽、高、局部 X 和窗台高。没有执行新的 Revit 建模。当前尺寸依赖近似尺度；深圳专用适配器不能直接泛化到其他照片集。
- 七项测试通过。复现旧结果只说明迁移一致，不能证明提取精度。下一步应把双基线深度及视角可信度作为独立证据接入，先验证侧向视差与多视图一致性。
