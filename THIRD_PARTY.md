# 来源与许可证

本仓库原创脚本采用MIT许可证。镜像中的Linux内核、Rockchip BSP、无线固件及Ubuntu/ROS软件包保留各自许可证，不受本仓库MIT许可重新授权。

- 原始板级镜像为tspi-1m-kernel6.1-ubuntu22-hdmi-20260522.img，官方资料及BSP/SDK源码入口为https://wiki.lckfb.com/zh-hans/tspi-rk3566/download-center.html 。该内核含厂商适配，通用Linux 6.1源码不能完整替代对应BSP源码。
- Ubuntu Base来自https://cdimage.ubuntu.com/ubuntu-base/releases/24.04/release/ ，软件包版本见packages.tsv；包内许可证通常位于/usr/share/doc/<package>/copyright。对应Ubuntu源码通过Ubuntu源获取，ROS源码入口为https://github.com/ros/rosdistro 。
- Rockchip格式参考为https://github.com/rockchip-linux/rkdeveloptool/blob/master/RKImage.cpp ，脚本内也保留了格式参考链接。

本项目不提供对第三方组件的额外授权。二次分发时应保留相应版权和许可证，并遵守对应源码提供要求。
