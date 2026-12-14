#!/usr/bin/env bash
set -euo pipefail
work=/root/tspi-noble-build
root="$work/noble-rootfs"
stock="$work/stock"
mkdir -p "$root"
mkdir -p "$stock"
mountpoint -q "$stock" || mount -o loop,ro,noload "$work/rootfs-stock.img" "$stock"
exec > >(tee -a "$work/build-rootfs.log") 2>&1
test -f "$stock/etc/os-release"
if ! test -f "$root/etc/os-release"; then
    tar -xpf "$work/downloads/ubuntu-base-24.04.5-base-arm64.tar.gz" -C "$root"
fi
cp /usr/bin/qemu-aarch64-static "$root/usr/bin/"
cp /etc/resolv.conf "$root/etc/resolv.conf"
if test -f "$root/etc/apt/sources.list.d/ubuntu.sources"; then
    mv -n "$root/etc/apt/sources.list.d/ubuntu.sources" "$root/etc/apt/sources.list.d/ubuntu.sources.base-backup"
fi
cat > "$root/etc/apt/sources.list" <<'EOF'
deb http://ports.ubuntu.com/ubuntu-ports noble main restricted universe multiverse
deb http://ports.ubuntu.com/ubuntu-ports noble-updates main restricted universe multiverse
deb http://ports.ubuntu.com/ubuntu-ports noble-security main restricted universe multiverse
EOF
mkdir -p "$root/usr/sbin"
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d"
chmod 755 "$root/usr/sbin/policy-rc.d"
if ! test -f "$work/downloads/ros2-apt-source.deb"; then
    version=$(curl -fsSL --retry 3 https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])')
    curl -fL --retry 3 -o "$work/downloads/ros2-apt-source.deb" "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${version}/ros2-apt-source_${version}.noble_all.deb"
fi
cp "$work/downloads/ros2-apt-source.deb" "$root/tmp/"
for point in dev proc sys; do mkdir -p "$root/$point"; done
cleanup_mounts() {
    for point in sys proc dev; do
        if mountpoint -q "$root/$point"; then umount "$root/$point"; fi
    done
}
trap cleanup_mounts EXIT
mountpoint -q "$root/dev" || mount --bind /dev "$root/dev"
mountpoint -q "$root/proc" || mount -t proc proc "$root/proc"
mountpoint -q "$root/sys" || mount --bind /sys "$root/sys"
chroot "$root" /bin/bash -c 'set -e; export DEBIAN_FRONTEND=noninteractive; dpkg --print-architecture; apt-get update; apt-get install -y ca-certificates curl; dpkg -i /tmp/ros2-apt-source.deb; apt-get update; apt-get install -y --no-install-recommends systemd-sysv udev kmod dbus-x11 libpam-systemd openssh-server sudo network-manager wpasupplicant wireless-tools net-tools psmisc file iproute2 iputils-ping rfkill bluez e2fsprogs parted python3 locales tzdata xfce4 lightdm lightdm-gtk-greeter xserver-xorg-core xserver-xorg-video-fbdev xserver-xorg-input-libinput xterm fonts-dejavu-core ros-jazzy-ros-base build-essential cmake python3-colcon-common-extensions python3-rosdep; locale-gen en_US.UTF-8; apt-get clean'
cleanup_mounts
trap - EXIT
printf 'LANG=en_US.UTF-8\n' > "$root/etc/default/locale"
printf 'lckfb\n' > "$root/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 lckfb\n::1 localhost ip6-localhost\n' > "$root/etc/hosts"
mkdir -p "$root/oem" "$root/userdata" "$root/etc/NetworkManager/conf.d" "$root/etc/X11/xorg.conf.d" "$root/usr/lib/modules" "$root/usr/lib/firmware"
cp "$stock/etc/fstab" "$root/etc/fstab"
cp -a "$stock/usr/lib/modules/." "$root/usr/lib/modules/"
cp -a "$stock/usr/lib/firmware/." "$root/usr/lib/firmware/"
cp -a "$stock/system" "$stock/vendor" "$root/"
for name in wifibt-init.sh wifibt-util.sh wifibt-sleep-hook.sh brcm_patchram_plus1; do cp -a "$stock/usr/bin/$name" "$root/usr/bin/"; done
for name in wifibt-info wifibt-chip wifibt-vendor wifibt-id wifibt-bus wifibt-device wifibt-module wifibt-quirk wifibt-tty bt-tty; do ln -sfn wifibt-util.sh "$root/usr/bin/$name"; done
cp "$stock/usr/lib/systemd/system/wifibt-init.service" "$root/etc/systemd/system/"
mkdir -p "$root/etc/systemd/system/wifibt-init.service.d"
cp -a "$stock/etc/systemd/system/wifibt-init.service.d/." "$root/etc/systemd/system/wifibt-init.service.d/"
printf '[device]\nwifi.scan-rand-mac-address=no\n' > "$root/etc/NetworkManager/conf.d/10-tspi-wifi.conf"
cat > "$root/etc/X11/xorg.conf.d/20-tspi-modesetting.conf" <<'EOF'
Section "Device"
    Identifier "Rockchip Graphics"
    Driver "modesetting"
    Option "AccelMethod" "none"
EndSection
EOF
mkdir -p "$root/etc/lightdm/lightdm.conf.d"
printf '[Seat:*]\nuser-session=xfce\ngreeter-session=lightdm-gtk-greeter\n' > "$root/etc/lightdm/lightdm.conf.d/50-tspi.conf"
# Account migration copies only the factory image accounts. It never reads live board credentials.
python3 - "$stock" "$root" <<'PY'
from pathlib import Path
import sys,os
stock,root=map(Path,sys.argv[1:])
for database in ('passwd','shadow','group','gshadow'):
    destination=root/'etc'/database
    lines=destination.read_text().splitlines()
    old={line.split(':')[0]:line for line in (stock/'etc'/database).read_text().splitlines()}
    names=('root','lckfb')
    for name in names:
        if name not in old: continue
        lines=[line for line in lines if line.split(':')[0]!=name]
        lines.append(old[name])
    destination.write_text('\n'.join(lines)+'\n')
home=root/'home/lckfb'; home.mkdir(parents=True,exist_ok=True)
if 'lckfb' in (root/'etc/passwd').read_text():
    import shutil
    shutil.copytree(root/'etc/skel',home,dirs_exist_ok=True)
    entry=[x for x in (root/'etc/passwd').read_text().splitlines() if x.startswith('lckfb:')][0].split(':')
    uid,gid=map(int,entry[2:4])
    for path,dirs,files in os.walk(home):
        os.chown(path,uid,gid)
        for f in files: os.chown(Path(path)/f,uid,gid,follow_symlinks=False)
PY
cat > "$root/usr/local/sbin/tspi-resize-filesystems" <<'EOF'
#!/bin/sh
set -eu
device_id=$(findmnt -rn -o MAJ:MIN / | tr -d '[:space:]')
device_name=$(sed -n 's/^DEVNAME=//p' "/sys/dev/block/$device_id/uevent")
rootdev="/dev/$device_name"
test -b "$rootdev"
resize2fs "$rootdev"
for label in oem userdata; do
    target=$(findfs "PARTLABEL=$label" 2>/dev/null || true)
    if test -n "$target"; then resize2fs "$target"; fi
done
touch /var/lib/tspi-filesystems-grown
EOF
chmod 755 "$root/usr/local/sbin/tspi-resize-filesystems"
cat > "$root/etc/systemd/system/tspi-ssh-hostkeys.service" <<'EOF'
[Unit]
Description=Generate device-specific SSH host keys
Before=ssh.service
[Service]
Type=oneshot
ExecStart=/usr/bin/ssh-keygen -A
[Install]
WantedBy=multi-user.target
EOF
cat > "$root/etc/systemd/system/tspi-resize-filesystems.service" <<'EOF'
[Unit]
Description=Grow Taishan Pi filesystems to configured partition sizes
After=local-fs.target
Before=ssh.service lightdm.service
ConditionPathExists=!/var/lib/tspi-filesystems-grown
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/tspi-resize-filesystems
[Install]
WantedBy=multi-user.target
EOF
chroot "$root" systemctl enable NetworkManager ssh wifibt-init tspi-resize-filesystems tspi-ssh-hostkeys serial-getty@ttyFIQ0 lightdm
chroot "$root" systemctl set-default graphical.target
chroot "$root" usermod -aG sudo,dialout,video,audio,plugdev lckfb
printf '\nsource /opt/ros/jazzy/setup.bash\n' >> "$root/root/.bashrc"
printf '\nsource /opt/ros/jazzy/setup.bash\n' >> "$root/home/lckfb/.bashrc"
printf 'nameserver 1.1.1.1\nnameserver 8.8.8.8\n' > "$root/etc/resolv.conf"
chmod 640 "$root/etc/shadow" "$root/etc/gshadow"
chroot "$root" dpkg --audit
chroot "$root" /bin/bash -c 'source /opt/ros/jazzy/setup.bash; python3 -c "import rclpy; print(\"ARM64 Jazzy rclpy import OK\")"'
cp "$root/etc/os-release" "$work/noble-os-release.txt"
chroot "$root" dpkg-query -W > "$work/noble-packages.tsv"
python3 - "$root" <<'PY'
from pathlib import Path
import sys
for key in (Path(sys.argv[1])/'etc/ssh').glob('ssh_host_*'):
    if key.is_file(): key.unlink()
PY
# Remove only build-specific service suppression and emulator from the new rootfs.
unlink "$root/usr/sbin/policy-rc.d"
unlink "$root/usr/bin/qemu-aarch64-static"
printf '' > "$root/etc/machine-id"
date -Is
echo ROOTFS_BUILD_COMPLETE
