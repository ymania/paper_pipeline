# AutoBIM-Blocks 开发者手册

**版本：0.1 ｜ 2026-12-16 ｜ Python API ｜ 深圳上沙 S01**

本引擎把已经标定的航片、稀疏点云和相机记录转换为可追溯的立面开口候选。开发者可以在 Python 中注册算法，指定依赖，运行到某个目标，再检查输出与历史 Revit 记录是否一致。

**先分清三种操作：** 回放存档、用原片重新提取、在 Revit 内生成模型。前两种已接入本引擎；第三种仍由独立 C# 插件完成。0.1 没有直接写 RVT 的 Python 方法，也不能仅替换照片目录就处理任意新建筑。

## 1. 选择运行入口

|你手上的材料|入口|得到什么|
|---|---|---|
|本地交付包 Blocks01.zip|解压后运行 replay.py|复算 IR，并独立核对打包的参数表与历史回读|
|深圳原片、相机索引、点云及清单|Pipeline.run("ir")|重新提取候选和重复列，无需安装 Revit|
|上述数据加历史 F04 工程资料|shenzhen.py 新目录|重算 F04 窗参数表并与历史 TSV 对账|
|只有新建筑照片|先做独立 SfM、尺度与坐标核验|当前版本不可直接套用深圳的场景和比例尺|

GitHub 仅存开发记录。下面的相对路径均以本地 AutoBIM-Blocks 目录为基准，不以研究仓库的 scenes 目录为基准。

### 1.1 环境和最小验证

本机验证组合：Python 3.11.18、NumPy 2.2.4、SciPy 1.15.2、OpenCV 4.11.0。文件摘要使用 Python 3.11 引入的 hashlib.file_digest。在工作区已有虚拟环境中，PowerShell 执行：

~~~powershell
$py = "../paper-reproduction/.venv/Scripts/python.exe"
& $py -m unittest -v test_engine
& $py replay.py
~~~

独立解压时可用自己的 Python 3.11 环境安装 numpy、scipy、opencv-python，再将上面的 $py 指向该解释器。模块直接从源码目录导入，不需要执行 pip install -e。回放预期输出 277 58，分别是区域条数与读回条数，不是精度。回放不重新检测图像，也不重建 F04 计划。

### 1.2 运行自己的第一个代码块

在引擎根目录保存下列代码并运行。示例使用本机的深圳资料，不调用 Revit；每次生成独立目录。输出为需复核的候选，保留触发原因，不修改上游结果。

~~~python
from pathlib import Path
from uuid import uuid4
from autobim import Pipeline, block, save

@block("qa.review", ("ir",))
def review(project, data):
    flagged = []
    for key, obj in data["objects"].items():
        reasons = []
        if obj["state"] != "candidate":
            reasons.append(obj["state"])
        if obj["shift"] > 0.20:
            reasons.append("verticalization_shift")
        if reasons:
            flagged.append({"id": key, "reasons": reasons, "photos": obj["sources"]})
    save(project.output / "review.json", flagged)
    return flagged

if __name__ == "__main__":
    root = Path.cwd().parent
    project = Pipeline(
        photos=root / "Journal/Flight/input/Shenzhen/archives/Shangsha Urban Village/images",
        runs=root / "AutoBIM-Scenes/runs",
        output=Path("runs") / ("qa-" + uuid4().hex[:8]),
        min_views=3,
    )
    records = project.run("qa.review")
    print(project.output, len(records))
~~~

0.20 m 是诊断阈值，不是施工验收标准。触发多个条件的对象只输出一次。若需要多个结果，应注册一个同时依赖多个块的汇总块，不要在相同输出路径上连续调用 run。

## 2. 引擎如何执行

~~~mermaid
flowchart LR
    A[photos 原片核验] --> B[planes 平面与校正]
    B --> C[regions 开口检测]
    C --> D[stacks 重复列]
    B --> E[ir 构件记录]
    C --> E
    D --> E
    E --> F[f04 历史项目适配]
    F --> G[readback 参数核对]
    E --> H[qa.review 自定义复核]
~~~

核心是 autobim/core.py 中的进程级 REGISTRY、block 装饰器和冻结配置 Pipeline。导入 autobim 时注册内置块；自定义模块必须先被导入。run 从目标沿依赖逆向遍历，检查循环，再按拓扑序同步执行。同一次运行的共享上游只执行一次，不同运行不共享计算结果。

函数签名为 fn(project, *inputs)。inputs 是依赖块的返回值，按注册顺序传入，不是文件名。单依赖写成 ("ir",)，不能省略逗号。下游共享同一个可变对象，约定只读；需要改动时显式复制。重复注册会报错，交互环境中重跑注册代码前应重启解释器。

|配置|类型和默认值|作用|
|---|---|---|
|photos|Path，必填|清单里照片文件名相对的原片目录|
|runs|Path，必填|上游数据根目录，不是本次输出目录|
|output|Path，必填|必须不存在；生成中间文件和日志|
|readback|Path，默认 None|仅 f04 和 readback 需要，传目录而非 TSV 路径|
|min_views|整数，默认 3|支持 2 至 4，按不同原片名计数；不改变上游检测|

### 内置块接口与落盘结果

|目标|直接依赖|返回值|相对于 output 的文件|
|---|---|---|---|
|photos|无|照片名到 SHA256 的映射|inputs.json|
|planes|photos|立面记录列表|vision/planes.json、校正 JPG|
|regions|planes|候选框列表|vision/regions.json、index.html 与 surfaces.obj 均在 vision 下|
|stacks|regions|重复窗列列表|stacks.json|
|ir|planes, regions, stacks|BIM-IR 字典|bim-ir.json|
|f04|ir|以窗号为键的参数表|f04-plan.json，额外记录推定假设|
|readback|f04|逐窗传递差与软件标识|verified.json，额外记录 TSV 摘要|

每个已执行块在 run.json 记录 block、requires、state 和 seconds。失败后写入异常信息并重新抛出；成功的中间文件可用于排查。依赖解析失败或输出目录已存在时，尚未创建日志。只看到某个文件不等于整条流程成功，需核对目标块状态。

## 3. 数据契约与几何含义

### 3.1 上游依赖

- runs/s01_bundle/manifest.json：逐张校验原始照片 SHA256；空清单、重复文件名或摘要不匹配应停止。
- runs/audit/scene.npz：历史稀疏点及近似局部坐标；runs/evidence10/index.sqlite：相机、坐标变换和二维观测。当前记录两个文件的摘要，但不自动证明二者属于同批重建。换数据必须重建索引并核对点号。
- runs/recover11/regions.json：F04 关联历史窗号时核对。readback 的父目录应有 assumptions.json，readback 目录内应有 readback.tsv。
- 运行完整本机样例：在根目录执行 python shenzhen.py runs/new01。已有目录不会被覆盖。不要将修改副本的 edited.tsv 当成基线表。

### 3.2 BIM-IR 0.1

顶层 schema 为 autobim.ir/0.1，units 为 approx_m。hosts 保存平面局部坐标系与支撑点，objects 保存候选，repetition 保存筛选前的重复列。重复列存在不代表整列都通过筛选。

|对象字段|含义|
|---|---|
|id、host|本次运行候选号和立面号，不是 Revit UniqueId|
|bbox_px|校正图上的左上角 x、y、宽 w、高 h；不是原始照片坐标|
|sources|支持该框的不同原片名，可与 inputs.json 关联|
|kind、origin|opening_hypothesis、estimated；并未判定真实窗型|
|width、height、x、sill|宽、高、中心距左边界距离、下沿距立面裁剪底部的高度，近似米|
|shift|从倾斜平面转为竖直墙时的中心水平位移，不是测量误差|
|state|candidate、few_views、boundary 或 conflict|

以当前固定采样率 32 px/m、图高 H、局部上向量 U 为例：

~~~text
width  = w / 32
height = h × U.z / 32
x      = (x_px + w / 2) / 32
sill   = (H - y_px - h) × U.z / 32
shift  = |y_px + h / 2 - H / 2| × hypot(U.x, U.y) / 32
~~~

改采样率时必须同步修改校正、候选尺寸阈值、重复节距和 IR 换算，不能只改一个常量。F04 依据历史 phase 和 pitch 重算楼层及层内窗台高，转为毫米后核对，不能直接用 IR 的 sill 对比 Revit 窗台高。

### 3.3 过滤与身份保护

先按独立照片数降序排列。证据不足记 few_views；距任意边界小于 4 px 记 boundary；与同一立面已保留候选相交或间距不足 3 px 记 conflict。其余记 candidate。该状态表示进入后续计算，不等于可以直接下单或自动开洞。

旧版编号取决于发现顺序。绑定 F04 历史记录前要求立面号、候选框和原片集合一致。算法升级造成框漂移时，应另建匹配审查表，不能绕过检查沿用旧 ID。回读校验检查窗号集合、UID 唯一性、宿主标记、宽高、局部 X 与窗台高，绝对差必须小于 0.01 mm。它不复核全部空间坐标、墙厚、宿主实体几何或模型持久化。

## 4. 复用审核和回归

|模块|处理方式|理由|
|---|---|---|
|recover11.py、regions11.py、stacks11.py|复用原版，位于 autobim/legacy|以函数调用，保留旧结果作回归参照|
|reconstruct.py|独立上游，不在库内导入|模块顶层解析命令行，执行重建需要外部环境|
|历史 prepare.py 与 Native.cs|只复用换算规则与回读结果|避免导入时改写文件或隐式启动工程软件|
|neural segmentation、stereo|尚未接入默认链路|需要单独检查尺度、遮挡、视差和失败样本|

S02 复核基准：184 张原片通过摘要校验；29 张不同原片生成 32 个立面局部视图；8 个面、277 个候选和 12 个重复组。201 个保留，73 个视角不足，3 个冲突。F04 有 58 条历史回读通过。新旧区域 JSON 相同只证明迁移一致，不能推导检测精度。

### 常见故障

|现象|先检查什么|
|---|---|
|KeyError 或 cycle|目标拼写、注册模块是否导入、依赖是否绕回自身|
|FileExistsError|换新输出目录；不要删除旧实验作为重试手段|
|照片名触发 ValueError|核对清单与原片，避免使用缩略图覆盖原片|
|candidate identity changed|查看候选框或来源变化，暂停自动绑定|
|mark mismatch|检查筛选阈值、工程批次、窗号缺失及重复|
|parameter 加窗号|核对米与毫米、基线与修改版、局部原点与楼层偏移|

## 5. 代码贡献规则与下一阶段

1. 新块先明确输入、输出、单位、坐标系和失败状态。不要在模块顶层启动程序或写工程文件。
2. 每个新增算法保留旧基线；在相同输入和相同覆盖分母下比较结果。增加正常、缺测、异常三个测试，保留失败样本。
3. 对每项参数分别标明观测、估计、规则推定或人工设计。现有 IR 只具备初步对象级来源；字段级来源与跨批稳定 ID 是待开发项。
4. 下一步优先独立接入多视角深度证据，再评估建筑细部。未通过几何验证时不得把纹理细节转成确认构件。室内设计与运维可复用构件身份，但不得将设计补全写成实测现状。

当前范围只有 Python。可视化编辑器、自然语言编排、跨运行缓存、通用插件隔离和自动写入 Revit 均不属于本版已验证能力。
