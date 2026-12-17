# Spatial 14｜FUNES 数据验收与富丽敦跨视角窗组

三包 29,198,882,821 字节，fetch124.py 与 cross04.py 校验 SHA256、ZIP CRC 和照片数。富丽敦 1981、玉皇阁 1433、塞利米耶 1122 张。每组抽 36 张做相邻匹配，满足几何测量门槛分别为 30/30、24/30、29/30。不代表全量建模。

本地 AutoBIM-Blocks：python hotel14.py；python hotel_detect14.py window；python hotel14.py 1；python hotel_detect14.py window；python hotel_tracks14.py。只读取原图，不读取包内网格、相机或点云。六幅预览后选择可见酒店招牌的连续 0121–0123 做试验，非随机测试集。

Grounding DINO 框分数至少 0.25，按宽 1920 缩放，LK 双向误差小于 1.2 px，基础矩阵 MAGSAC 筛选，每条边至少 5 个内点且占源框有效点一半以上，一对一贪心配对，三边闭环后留 3 个窗组。runs/hotel14/tracks.json 记录跨图编号与框。不是单扇窗、米制尺寸或 RVT。下一步扩大视角与立面校正，核验重复窗误配。
