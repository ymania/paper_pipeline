# AutoBIM Studio 0.49｜Windows 本地版

双击 AutoBIM-Studio.exe，无需安装 Python。单文件首次启动会解压到临时目录。内置本地研究样例，不宜直接公开分发。

## 从参数到原生构件

1. 选择庭院、办公、框架、公寓、侧入口或阻断测试。工作视图是首层墙、门窗示意，不是三维渲染。
2. 在参数代码页修改设计块，例如 Levels.interval（层高，米），点预览，再点生成并分析通行。切换模板会替换未运行的修改。可从输出目录重新导入 input.json。
3. 结果按次保存在用户目录 Documents/AutoBIM Studio/Runs。design/trace.json 记录候选宽度与路径；manifest.json 记录状态及哈希。无解时不写 selected.tsv。通行测试不是规范审查。
4. 有解时关闭已有 Revit，选择写入 Revit 2024。需本机授权、支持宿主窗的建筑模板、允许临时加载插件。关注加载对话框。输出位于 Revit-*/Check-*/Scene.rvt，成功回读后生成 design/bound.scene.json。此按钮始终针对最近通过的设计任务，不导出观测候选。
5. 模型库自动发现上级目录下 Journal/V8/RVT，也可自行选择文件夹。双击用系统关联应用打开。库文件未嵌入 EXE。

## 两条研究工具

- F04：重新核验内置图像掩膜、深度、原生构件回读和编辑差值，输出 audit/objects.csv。证据不足不等于构件错误。
- 高斯融合：选择内置样例或含 views.json、support.npz、编号 PNG 与 NPZ 的兼容目录。输出 fusion/observed.scene.json 及标记图，不包含从照片训练或自动反演 RVT。

## 本机验收与复建

EXE 自测退出码 0。六模板编译，庭院 236 节点、1.40 m，构件表与 c44b 基准 SHA256 一致；阻断无解；F04 原生窗 58（52 证据不足、2 复核、4 支持）；融合 10 个候选；模型库检出 64 个文件。提取的插件以 Revit 2024 API 编译通过；未实测本版 Revit 启动、写入及回读。

在仓库根目录使用 Python 3.11、PyInstaller 6.22.3、numpy 2.2.4、Pillow 11.1.0、opencv-python 4.11.0.86。需要另备本机 Journal/V9/input 和 output/preview33，位置见构建脚本。执行 .\Build-Desktop49.ps1 -Python python 。用 AutoBIM-Studio.exe --smoke-test 新目录 运行验收并读取 test.json。
