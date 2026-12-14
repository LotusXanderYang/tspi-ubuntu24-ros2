Ubuntu 24.04.5 ARM64、XFCE、ROS 2 Jazzy Base与开发工具，保留官方6.1.141引导和内核。适用于泰山派1M/RK3566的128GB eMMC扩容版本，root80GiB，其余userdata。

已修复首次扩容时findmnt尾随空格造成的错误。v1应用同等补丁后实测可启动、串口登录并扩容；当前v2整包通过离线ext4及RKFW/RKAF校验，外设未完整验证。非官方固件。

下载.img.xz及SHA256SUMS，校验后解压，通过RKDevTool“升级固件”刷入。刷机会覆盖原系统。原装16GB版本不能使用本镜像。
