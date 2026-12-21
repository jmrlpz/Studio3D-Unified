"""Resource selection for a bounded CPU-only still/stereo measurement, not for render or film."""
from contextlib import contextmanager
from pathlib import Path
import math
import os
import shutil
import sqlite3
import tempfile
from .base import Exhausted, ram, require, root_dir, serial, stamp

MIB=1024**2

def budget(source):
    """Only admit modes known not to start Blender/FFmpeg. Read only image headers."""
    from .recover import acquire
    from PIL import Image
    mode, files=acquire(root_dir(source))
    if mode not in ('cutout','stereo'):return None
    sizes=[]
    for role,path in files.items():
        if role=='camera':continue
        if path.stat().st_size>64*MIB:return None
        with Image.open(path) as im:
            if im.format not in ('JPEG','PNG') or min(im.size)<96 or im.width*im.height>24_000_000:return None
            sizes.append(im.size)
    if not sizes or len(sizes)>3 or len(set(sizes))!=1:return None
    w,h=sizes[0]
    # Conservative reservation, not a claimed strict process-RSS bound. Permit one
    # concurrent numeric worker on this host; preserve substantial OS headroom.
    decode=math.ceil(w*h*(16+8*len(sizes))/MIB)
    working=640 if mode=='stereo' else 384
    return {'mode':mode,'input_px':[w,h],'images':len(sizes),'task_mib':decode+working,'os_headroom_mib':768,'disk_reserve_mib':1024}

def free_ram_mib():
    m=ram() or {}
    if type(m.get('free_mib')) is int:return m['free_mib']
    if os.name=='posix':
        try:
            for line in Path('/proc/meminfo').read_text().splitlines():
                if line.startswith('MemAvailable:'):return int(line.split()[1])//1024
        except (OSError,ValueError):pass
    return None

def admit(resource, measured, free_disk_mib):
    if measured is None:return False
    required=resource['task_mib']+resource['os_headroom_mib']
    if measured<required:raise Exhausted(f"CPU measurement waiting: available {measured} MiB; reserve {required} MiB. Retry with fewer busy applications or a calibrated smaller input.")
    if free_disk_mib<resource['disk_reserve_mib']:raise Exhausted("CPU measurement waiting: keep at least 1024 MiB of output-disk reserve.")
    return True

@contextmanager
def measurement_lane(source,out):
    try:allocation=budget(source)
    except (OSError,ValueError):allocation=None
    if allocation is None or free_ram_mib() is None:
        # Clips, unsupported/deferred modes and unmeasurable hosts keep the
        # existing exclusive renderer/inference lane; never bypass native work.
        with serial():yield
        return
    out=Path(out).absolute()
    while not out.exists() and out.parent!=out:out=out.parent
    file=Path(tempfile.gettempdir())/('studio3d-cpu-measure-'+stamp(str(Path.home()))[:12]+'.lock')
    require(not file.is_symlink(),'Invalid CPU measurement lock')
    db=sqlite3.connect(file,timeout=1)
    try:
        try:db.execute('BEGIN IMMEDIATE')
        except sqlite3.OperationalError as exc:raise Exhausted('Another bounded CPU measurement is busy. Retry after it finishes.') from exc
        if not admit(allocation,free_ram_mib(),shutil.disk_usage(out).free//MIB):
            with serial():yield
        else:yield
    finally:db.close()

