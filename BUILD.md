# 构建

在独立Ubuntu24.04/WSL2环境运行。需要root进行loop挂载和chroot，使用QEMU执行ARM64用户态。脚本不访问或刷写实体开发板。

1. 安装qemu-user-static、binfmt-support、e2fsprogs、curl、python3、numpy和numba，确认系统已注册qemu-aarch64 binfmt。
2. 从官方取得tspi-1m-kernel6.1-ubuntu22-hdmi-20260522.img，放在仓库根目录。必须匹配SHA256 ad0e815e4c975ac469975e38d09e4db3c23d4d17d04be5da8162cf2a9e7fca04。
3. 运行sudo python3 firmware-work/extract-stock-rootfs.py。只读挂载/root/tspi-noble-build/rootfs-stock.img至/root/tspi-noble-build/stock。
4. 在/root/tspi-noble-build/downloads下载并校验官方ubuntu-base-24.04.5-base-arm64.tar.gz及其SHA256SUMS。运行sudo bash firmware-work/build-noble-rootfs.sh，构建桌面及Jazzy用户态，保留厂商模块/固件。ARM64模拟安装可能较慢。
5. 运行sudo bash firmware-work/finalize-noble-rootfs.sh，生成、检查并缩小ext4根文件系统。此脚本拒绝覆盖已有输出，失败后先检查留下的文件再处理。
6. 安装requirements.txt依赖，运行python3 firmware-work/pack_noble_image.py --rootfs firmware-work/ubuntu24-rootfs.img --output dist/tspi-ubuntu24-jazzy-80g-v2.img --report dist/verification.json。先自行创建dist目录。此阶段验证原始镜像SHA256与CRC，生成新包并逐项比较保留组件。
7. 使用xz压缩成.img.xz，发布文件的SHA256单独记录。

脚本以这一份官方固件的布局、PARTUUID与128GB存储规划为前提。其他镜像版本须重新检查结构，不能直接套用。内核/模块不重新编译；GPU/ISP/NPU专有用户态未迁移。首次启动扩容逻辑位于firmware-work/tspi-resize-filesystems。
