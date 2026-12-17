# Spatial 17｜富丽敦凹窗漏空与切割验证

Hotel16e 创建竖井洞口、后墙和窗，但没有侧墙和底板，原测试只验宿主、洞数及总体积下降。不是贴图缺失。Hotel17 增加 Regenerate 与标高、类型非空检查，NewFootPrintRoof 仍报 ArgumentNullException，不能断定具体空参数。早期直接切割的重叠异常也未定位到单一原因。当前成功路径为挤出屋面加竖井。

Journal/Hotel17b 在新目录 powershell -ExecutionPolicy Bypass -File Launch.ps1，新增 14 面斜顶侧墙和一块低于竖井起点 10 mm 的底板。生成时拒绝出界及重叠轴位。重开验证每洞 9 条竖线不穿屋面但穿底板、左右各一条穿屋面，另查 49 个窗宿主、7 洞、14 侧墙。提交前参数差 0 不是几何结果；提交后及重开实体减量 5.387306837 m³，理论 5.387306835 m³，零警告，PASS。未验证全封闭、防水及未来楼板与竖井干涉。

旧源 F6B3B34E1170D98FF41D87883DFE78EE264AA5E93E4C36E06EB22F14B5F6CCDE

新源 817AAAAAD68505C8C24649AF5BB361D611A800A5ABD6D6BEC78332F3449B8E48

RVT E71B26A2C8AF6C4382C436791AEC02042D64E89A2EFD26D6039AE8F2EBE22C8E

差异 Hotel17b/fix.patch；回退直接打开 Hotel16e 原模型。
