import json
from pathlib import Path
import shutil

base = Path(__file__).resolve().parent.parent
layout = json.loads((base/'firmware-work/source-layout.json').read_text())
work = Path('/root/tspi-noble-build')
work.mkdir(exist_ok=True)
source = base/'tspi-1m-kernel6.1-ubuntu22-hdmi-20260522.img'
with source.open('rb') as src:
    for name in ('rootfs','oem','userdata'):
        entry = layout[name]
        dest = work/(name+'-stock.img')
        if dest.exists():
            assert dest.stat().st_size == entry['length'], 'Partial file requires inspection'
            continue
        src.seek(entry['offset'])
        with dest.open('xb') as out:
            remaining = entry['length']
            while remaining:
                chunk = src.read(min(16*1024**2,remaining))
                assert chunk
                out.write(chunk)
                remaining -= len(chunk)
        print(name,dest.stat().st_size,flush=True)
