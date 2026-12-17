# 07 | 四轮机器人外立面复测

目标平台 [Jackal J100](https://docs.clearpathrobotics.com/docs/ros/supported-components/)，不是专用驱动。ROS 2 采集端未接硬件测试。保持原有反演与投影算法，仿真地面站位不等于可行驶路径。参考 InteriorNet 将轨迹和评测分开记录。

    python robot07.py robot_run
    python robot07.py robot_run/six --replay
    python -m unittest test_robot07 test_inverse06 test_lifecycle test_rgb_audit

工作站需要 numpy、scipy、opencv-python。每栋四面各两站，离墙 26 m、相机高 1.2 m 为仿真假设，不是产品参数。单位米。六层 85 窗：连续四站、规划四站、八站可估 35、46、81；四层 57 窗为 25、32、57。两栋四站均只检出 2/4，八站均为 4/4，误报 0，变化窗 MAE 17.5 mm。两栋共用场景生成器和改动规则，不是独立真实测试。

## 真机接入准备

ROS 2 环境还需要 rclpy、sensor_msgs、tf2_ros、cv_bridge。复制 station07.json，替换实际话题、车体帧、站号及实测地图到建筑变换，示例单位阵仅供仿真。输入必须是经校正、重投影至示例 K 的 800×640 单目图；不支持任意内参。机器人静止后每站每期运行一次：

    python capture07.py station07.json raw/baseline/view00
    python capture07.py station07.json raw/repeat/view00

分别在不同日期采集，使用同步时钟，至少四个站号。TF 查询时刻为图像时间，不是定位精度验证。相机信息时间差限 20 ms，复站偏差限 2 cm、0.1 度，均为初始门限。raw/parameters.json 放入实测基线参数（格式见 six/parameters.json）。仅适用规则立面、统一基线窗宽；实地需先用已知尺寸检查投影对齐。

    python pair07.py raw ready
    python robot07.py ready --replay > candidates.json

只读图像与 TF，无运动指令。先用录包验证时间戳、标定、重复定位与遮挡，再现场复测。结果为待审核草稿，不能直接写入正式模型。
