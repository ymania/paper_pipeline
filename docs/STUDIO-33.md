# 33｜独立高斯渲染和三维可见性证据

安装 splatlab/requirements.txt，使用 CUDA GPU。解压交付包，在根目录运行：

    python -m splatlab.renderer scene.npz output/new --views views.json
    python -m splatlab.support scene.npz output/new
    python -m splatlab.check_renderer
    python -m splatlab.check

输出目录必须不存在。views.json 中 R、t 为世界到相机，x_cam=R x_world+t，step 为投影雅可比的差分步长。修改 R 或 t 即可指定新相机。要从阶段32的 stats.json 和 COLMAP 导出九视角，改用 python -m splatlab.renderer output/gs32b/scene.npz output/nine --sparse data/fullerton-hotel/sparse/0。渲染不需要照片或训练迭代。当前是 Python API 和批量命令行，不是 Revit 实时视口插件。

本机 640×360：原始0121视图与阶段32导出图的每个 RGB 字节一致。虚拟相机采用0121和0122相机中心中点和旋转球面插值，沿用0121内参。alpha 大于0.5占比87.72%，没有该视点的实拍真值。

每像素按透射率乘不透明度累计颜色，owner 是最大贡献高斯的行号（空白为 -1），depth 和 depth_std 是加权相机轴深度及标准差，单位为场景单位，dominance 为最大权重占比。非真实表面或米制距离。

对每个候选掩码内有足够覆盖的像素计算 alpha × dominance / (1 + (depth_std / (0.02 × depth))²)。每视角每个高斯最多取一次最大值。以0.25为暂定门槛，九个真实机位、不加语义掩码，60000个高斯有17011个至少一次达标，12345个至少两次，9853个至少三次。不是语义准确率；阈值未标定，最大贡献策略会漏掉次要高斯。不要将插值视角当独立证据。

下一验收：真实窗掩码与遮挡边界，对比中心投影和可见性加权，再据多视角一致性拟合开口。此阶段没有生成新 RVT。
