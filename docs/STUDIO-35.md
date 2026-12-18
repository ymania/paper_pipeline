# 35｜恢复原计划 24–26：场景协议、参数语言与构件注册

本轮暂停照片反演。studio/dsl.py 按声明顺序编译 JSON，使用 @block 注册 Levels、Wall、WindowArray。studio.scene/1 的节点以米为单位，Wall.level 指向楼层，Window.host 指向墙，实例 type 控制共享窗型。输出 scene.json 与 Revit 消费的 scene.tsv。当前为新增设计入口，尚未统一旧照片和高斯入口。注册目前仅在 Python 端，新增原生类别还需实现后端。

    python -m unittest discover -s studio/tests
    ./Run-DSL.ps1 -Config revit/dsl/apartment.json
    ./Run-DSL.ps1 -Config revit/dsl/office.json -BuildRvt -Revit D:\Revit\Revit.exe -Template D:\Templates\DefaultCHSCHS.rte

需要 Revit 2024、含单层墙型和可修改宽高的宿主窗族的建筑模板。启动器会临时注册插件，运行前审查代码。每次编译新建目录，不覆盖原项目。修改 count_levels、interval、start、end、thickness、columns、width、height、sill 后重编译。校验宿主存在、重复数组、洞口间距及高度；尚未做全局碰撞求解。

两份设计输入复用同一份 C#，独立运行、保存、重开。7层公寓 25×12 m，28墙168窗；4层办公 18×16 m，16墙72窗。检查墙厚、窗尺寸、位置、宿主及数量。8组窗型各加宽50 mm，检查墙体积减少后回滚。保存前均0警告，Studio 24项测试通过。无用户照片参与，不是未知实景泛化验证。仅墙窗外壳，未建楼板、屋顶、房间、门或机电。
