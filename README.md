# 泰山派 Ubuntu 24.04 + ROS 2 Jazzy

适用于泰山派 **1M / RK3566、128 GB eMMC** 的实验镜像。根分区80 GiB，其余约36 GiB用于userdata。**不能刷入原装16 GB eMMC版本。**

- Ubuntu 24.04.5 ARM64、原厂Linux 6.1.141内核与设备树。
- XFCE桌面、ROS 2 Jazzy Base、GCC/CMake/colcon、SSH和NetworkManager。
- 首次启动自动扩容，已修复findmnt尾随空格导致的扩容失败。

## 使用

1. 下载 [镜像](https://github.com/LotusXanderYang/tspi-ubuntu24-ros2/releases/download/v0.1.0/tspi-ubuntu24-jazzy-80g-v2.img.xz) 和 [SHA256SUMS](https://github.com/LotusXanderYang/tspi-ubuntu24-ros2/releases/download/v0.1.0/SHA256SUMS)。用7-Zip或xz解压得到.img。
2. 备份板端数据，使用RKDevTool的“升级固件”刷入完整镜像。刷机会覆盖原系统。
3. 通过串口登录，参数为1500000、8N1、无流控。账号密码沿用所依赖的官方镜像，首次登录后请用passwd修改密码。
4. 登录后用df -h / /userdata查看容量。Jazzy环境随Bash自动加载。

v1加同等补丁已实测启动、串口登录及扩容，根文件系统约79G、userdata约36G。此v2整包已完成离线校验，尚未单独完成刷机回归。Wi-Fi、蓝牙、HDMI和机器人外设尚未完整验证；桌面使用软件渲染，未移植旧版GPU/ISP/NPU用户态加速库。

基于[立创官方Ubuntu22镜像及BSP](https://wiki.lckfb.com/zh-hans/tspi-rk3566/download-center.html)和[Canonical Ubuntu Base 24.04 ARM64](https://cdimage.ubuntu.com/ubuntu-base/releases/24.04/release/)构建，属于社区实验移植。构建步骤见[BUILD.md](BUILD.md)，许可证范围见[THIRD_PARTY.md](THIRD_PARTY.md)。
