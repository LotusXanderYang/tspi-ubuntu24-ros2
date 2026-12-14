#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "$0")/.." && pwd)
work=/root/tspi-noble-build
root="$work/noble-rootfs"
image="$work/ubuntu24-rootfs.img"
dest="$project/firmware-work/ubuntu24-rootfs.img"
test -f "$work/noble-packages.tsv"
test ! -e "$image"
test ! -e "$dest"
for point in dev proc sys; do ! mountpoint -q "$root/$point"; done
exec > >(tee -a "$work/finalize.log") 2>&1
if test -f "$root/etc/apt/sources.list.d/ubuntu.sources"; then
    mv -n "$root/etc/apt/sources.list.d/ubuntu.sources" "$root/etc/apt/sources.list.d/ubuntu.sources.base-backup"
fi
du -sh "$root"
truncate -s 6G "$image"
mke2fs -q -t ext4 -F -L rootfs -O ^metadata_csum_seed,^orphan_file -d "$root" "$image"
e2fsck -fy "$image"
resize2fs -M "$image"
blocks=$(dumpe2fs -h "$image" 2>/dev/null | awk '/^Block count:/{print $3}')
blocksize=$(dumpe2fs -h "$image" 2>/dev/null | awk '/^Block size:/{print $3}')
truncate -s "$((blocks * blocksize))" "$image"
e2fsck -fn "$image"
sha256sum "$image" > "$work/rootfs-sha256.txt"
cp "$image" "$dest"
cp "$work/noble-os-release.txt" "$project/firmware-work/noble-os-release.txt"
cp "$work/noble-packages.tsv" "$project/firmware-work/noble-packages.tsv"
cp "$work/rootfs-sha256.txt" "$project/firmware-work/rootfs-sha256.txt"
echo ROOTFS_IMAGE_COMPLETE
