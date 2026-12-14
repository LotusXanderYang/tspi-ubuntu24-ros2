"""Repack the inspected vendor RKFW with a new rootfs and 80 GiB root partition.

Preserves boot-chain and peripheral payloads. Writes a separate experimental file.
Requires the existing format verifier, NumPy and Numba on the Windows host.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import prepare_root100 as rk

base=Path(__file__).resolve().parent.parent
parser=argparse.ArgumentParser()
parser.add_argument('--rootfs',type=Path,default=base/'firmware-work/ubuntu24-rootfs.img')
parser.add_argument('--output',type=Path,default=base/'tspi-1m-kernel6.1-ubuntu24-jazzy-xfce-root80GiB-experimental.img')
parser.add_argument('--report',type=Path,default=base/'firmware-work/verification-ubuntu24.json')
args=parser.parse_args()
source=base/'tspi-1m-kernel6.1-ubuntu22-hdmi-20260522.img'
rootfs=args.rootfs
output=args.output
partial=output.with_suffix('.img.partial')
assert rootfs.is_file(), 'New rootfs missing'
assert not output.exists() and not partial.exists(), 'Refusing overwrite'
original=rk.parse(source)
source_check=rk.verify(source,original)
assert source_check['sha256']=='ad0e815e4c975ac469975e38d09e4db3c23d4d17d04be5da8162cf2a9e7fca04'
old=original['parameter']
new=old.replace(b'0x01800000@0x00078000(rootfs)',b'0x0a000000@0x00078000(rootfs)')
new=new.replace(b'0x00040000@0x01878000(oem)',b'0x00040000@0x0a078000(oem)')
new=new.replace(b'-@0x018b8000(userdata:grow)',b'-@0x0a0b8000(userdata:grow)')
assert len(new)==len(old) and new!=old
wrapper=b'PARM'+struct.pack('<I',len(new))+new+struct.pack('<I',rk.crc_slow(new))
header=bytearray(rk.read_at(source,original['af'],2048))
entries=list(original['entries'].items())
position=2048
members=[]
for index,(name,entry) in enumerate(entries):
    length=rootfs.stat().st_size if name=='rootfs' else len(wrapper) if name=='parameter' else entry['length']
    allocation=(length+2047)//2048
    at=140+112*index
    # These bytes are reserved path suffixes used by RKAF for >4 GiB sizes.
    header[at+82:at+92]=bytes(10)
    if position>>32:
        header[at+82]=72
        struct.pack_into('<I',header,at+83,position>>32)
    if length>>32:
        header[at+87]=72
        struct.pack_into('<I',header,at+88,length>>32)
    struct.pack_into('<I',header,at+96,position & 0xffffffff)
    struct.pack_into('<I',header,at+104,allocation)
    struct.pack_into('<I',header,at+108,length & 0xffffffff)
    if name=='rootfs':struct.pack_into('<I',header,at+92,0x0a000000)
    if name=='oem':struct.pack_into('<I',header,at+100,0x0a078000)
    if name=='userdata':struct.pack_into('<I',header,at+100,0x0a0b8000)
    members.append((name,entry,length,allocation))
    position+=allocation*2048
struct.pack_into('<I',header,4,position & 0xffffffff)
prefix=bytearray(rk.read_at(source,0,original['af']))
struct.pack_into('<I',prefix,0x25,(position+4)&0xffffffff)
# Rockchip's RKImage.cpp uses reserved[14:16] == HI and reserved[16:20]
# for the high 32 bits of firmware size. The smaller rootfs must clear the old high word.
if prefix[0x37:0x39]==b'HI':
    struct.pack_into('<I',prefix,0x39,(position+4)>>32)
else:
    assert position+4 < 2**32
md5=hashlib.md5(); crc=0
with partial.open('xb') as dst,source.open('rb') as src:
    def write(data,in_rkaf=True):
        global crc
        dst.write(data);md5.update(data)
        if in_rkaf:crc=rk.crc_fast(data,crc)
    write(prefix,False);write(header)
    for name,entry,length,allocation in members:
        print('Packing',name,length,flush=True)
        if name=='parameter':write(wrapper)
        else:
            payload=rootfs.open('rb') if name=='rootfs' else src
            if name!='rootfs':payload.seek(entry['offset'])
            remaining=length
            while remaining:
                data=payload.read(min(rk.CHUNK,remaining));assert data
                write(data);remaining-=len(data)
            if name=='rootfs':payload.close()
        write(bytes(allocation*2048-length))
    trailer=struct.pack('<I',crc)
    dst.write(trailer);md5.update(trailer);dst.write(md5.hexdigest().encode('ascii'))
modified=rk.parse(partial)
outer=rk.read_at(partial,0,102)
outer_length=struct.unpack_from('<I',outer,0x25)[0]
if outer[0x37:0x39]==b'HI':outer_length+=struct.unpack_from('<I',outer,0x39)[0]<<32
assert outer_length+modified['af']==modified['size']-32
output_check=rk.verify(partial,modified)
assert modified['parts'][5]['sectors']*512==80*1024**3
payloads={}
def digest_member(path,entry):
    digest=hashlib.sha256()
    with path.open('rb') as f:
        f.seek(entry['offset']);remaining=entry['length']
        while remaining:
            data=f.read(min(rk.CHUNK,remaining));assert data
            digest.update(data);remaining-=len(data)
    return digest.hexdigest()
for name,entry in entries:
    if name in ('rootfs','parameter'):continue
    before=digest_member(source,entry)
    after=digest_member(partial,modified['entries'][name])
    assert before==after, f'Unexpected payload change {name}'
    payloads[name]=before
assert digest_member(partial,modified['entries']['rootfs'])==hashlib.file_digest(rootfs.open('rb'),'sha256').hexdigest()
partial.rename(output)
report={'source':str(source),'output':str(output),'source_checks':source_check,'output_checks':output_check,
        'partitions':modified['parts'],'preserved_payloads_sha256':payloads,
        'rootfs_sha256':digest_member(output,modified['entries']['rootfs']),
        'status':'Offline verified experimental image; hardware boot and peripherals NOT tested',
        'rootfs_growth':'First-boot service grows ext4 to 80 GiB partition',
        'display':'XFCE with software modesetting, vendor GPU/ISP/NPU userspace not migrated'}
args.report.write_text(json.dumps(report,indent=2),encoding='utf-8')
(base/'firmware-work/parameter-ubuntu24-root80GiB.txt').write_bytes(new)
print(json.dumps(report,indent=2),flush=True)
