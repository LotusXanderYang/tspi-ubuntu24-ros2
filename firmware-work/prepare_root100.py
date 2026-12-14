"""Prepare this specific RKFW image without altering any component payload.

Format references:
https://github.com/neo-technologies/rockchip-mkbootimg/blob/master/afptool.c
https://github.com/suyulin/afptool-rs/blob/main/src/unpack.rs
Rockchip CRC uses polynomial 0x04c10db7, initial 0, non-reflected, no xorout.
Requires numpy and numba. No device access; never overwrites the input/output.
"""
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import time

import numpy as np
from numba import njit

BASE = Path(__file__).resolve().parent.parent
SOURCE = BASE / 'tspi-1m-kernel6.1-ubuntu22-hdmi-20260522.img'
CHUNK = 16 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def u32(data, offset=0):
    return struct.unpack_from('<I', data, offset)[0]


def crc_slow(data, crc=0):
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04c10db7 if crc & 0x80000000 else 0)) & 0xffffffff
    return crc


TABLE = np.array([crc_slow(bytes([i])) for i in range(256)], dtype=np.uint32)


@njit
def crc_loop(data, crc, table):
    value = np.uint32(crc)
    for byte in data:
        index = ((value >> 24) ^ np.uint32(byte)) & 255
        value = np.uint32((value << 8) ^ table[index])
    return value


def crc_fast(data, crc=0):
    return int(crc_loop(np.frombuffer(data, dtype=np.uint8), np.uint32(crc), TABLE))


def read_at(path, offset, size):
    with path.open('rb') as f:
        f.seek(offset)
        data = f.read(size)
    require(len(data) == size, 'Truncated image')
    return data


def parse(path):
    size = path.stat().st_size
    outer = read_at(path, 0, 102)
    require(outer[:4] == b'RKFW' and outer[4] == 102, 'Unexpected RKFW header')
    af = u32(outer, 0x21)
    end = size - 36  # RKAF CRC followed by 32-byte ASCII MD5
    require((end + 4 - af) & 0xffffffff == u32(outer, 0x25), 'RKFW length mismatch')
    h = read_at(path, af, 2048)
    require(h[:4] == b'RKAF', 'Missing RKAF')
    require((end - af) & 0xffffffff == u32(h, 4), 'RKAF length mismatch')
    count = u32(h, 136)
    require(count == 10, 'Unexpected package inventory')
    entries = {}
    prev_end = 2048
    for i in range(count):
        pos = 140 + 112 * i
        e = h[pos:pos+112]
        name = e[:32].split(b'\0')[0].decode('ascii')
        offset = u32(e, 96) + ((u32(e, 83) << 32) if e[82] == 72 else 0)
        length = u32(e, 108) + ((u32(e, 88) << 32) if e[87] == 72 else 0)
        allocation = u32(e, 104) * 2048
        require(prev_end <= offset and 0 < length <= allocation, 'Invalid package layout')
        require(af + offset + allocation <= end, 'Package outside RKAF')
        prev_end = offset + allocation
        entries[name] = dict(header_offset=af+pos, offset=af+offset, length=length,
                             flash_sector=u32(e, 100), partition_sectors=u32(e, 92))
    p = entries['parameter']
    wrapper = read_at(path, p['offset'], p['length'])
    require(wrapper[:4] == b'PARM' and u32(wrapper, 4)+12 == len(wrapper), 'Bad PARM')
    parameter = wrapper[8:-4]
    require(crc_slow(parameter) == u32(wrapper, len(wrapper)-4), 'Bad PARM CRC')
    parts = []
    for length, start, label in re.findall(rb'(0x[0-9a-f]+|-)@(0x[0-9a-f]+)\(([^)]+)\)', parameter):
        parts.append(dict(name=label.decode().split(':')[0], start=int(start,16),
                          sectors=None if length == b'-' else int(length,16)))
    require(len(parts) == 8, 'Unexpected GPT partition count')
    for i, part in enumerate(parts):
        if i:
            require(parts[i-1]['start'] + parts[i-1]['sectors'] == part['start'], 'Gap or overlap')
        if part['name'] in entries:
            e = entries[part['name']]
            require(e['flash_sector'] == part['start'], 'Flash address disagrees with parameter')
            require(e['partition_sectors'] == (part['sectors'] or 0xffffffff), 'Partition size mismatch')
            if part['sectors']:
                require(e['length'] <= part['sectors']*512, 'Payload larger than partition')
    require(parts[-1]['name'] == 'userdata' and parts[-1]['sectors'] is None, 'Missing grow partition')
    require(b'uuid:rootfs=614e0000-0000-4b53-8000-1d28000054a9\n' in parameter, 'Root UUID changed')
    return dict(size=size, af=af, end=end, entries=entries, parameter=parameter, parts=parts)


def verify(path, meta):
    md5, sha = hashlib.md5(), hashlib.sha256()
    crc = 0
    done = 0
    t = time.monotonic()
    with path.open('rb') as f:
        while done < meta['size']:
            b = f.read(min(CHUNK, meta['size']-done))
            require(bool(b), 'Unexpected EOF')
            sha.update(b)
            md5.update(b[:max(0, min(len(b), meta['size']-32-done))])
            lo, hi = max(meta['af']-done, 0), min(meta['end']-done, len(b))
            if hi > lo:
                crc = crc_fast(b[lo:hi], crc)
            done += len(b)
            if time.monotonic()-t > 20:
                print(f'Checking {path.name}: {done/meta["size"]:.0%}', flush=True)
                t = time.monotonic()
    stored_md5 = read_at(path, meta['size']-32,32).decode('ascii')
    require(md5.hexdigest() == stored_md5, 'RKFW MD5 mismatch')
    require(crc == u32(read_at(path,meta['end'],4)), 'RKAF CRC mismatch')
    return dict(sha256=sha.hexdigest(), md5_trailer=stored_md5, rkaf_crc32=f'{crc:08x}', bytes=done)

