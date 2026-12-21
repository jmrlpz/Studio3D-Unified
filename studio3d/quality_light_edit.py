"""Local opt-in runner for a single compare-and-swap AREA energy edit."""
from pathlib import Path

from .base import ROOT,blender,digest,invoke,read,require,root_dir,write
from .tech_registry import _local


def bounded(value,mn,mx):
    require(type(value) in (int,float) and mn<=value<=mx,'Energy is outside the authorized range')
    return float(value)


def scope(source,out,light,low,high):
    source,out=root_dir(_local(source)),root_dir(_local(out))
    require(source.is_file() and source.suffix.lower()=='.blend' and source.stat().st_size<64*(1<<20),
            'Supply a trusted local .blend under 64 MiB')
    require(out.parent.is_dir() and not out.exists(),'Use a new derivative output directory')
    require(type(light) is str and 1<=len(light.strip())<=90 and light.isprintable(),'Specify one exact native light name')
    low,high=bounded(low,0,2500),bounded(high,0,2500)
    require(low<high,'Authorize an actual bounded energy range')
    return dict(source=source,out=out,light=light,low=low,high=high,source_sha=digest(source))


def change(s,expected_w,requested_w):
    """This exact operator is shared by the direct native and MCP experimental transport."""
    expected=bounded(expected_w,s['low'],s['high'])
    requested=bounded(requested_w,s['low'],s['high'])
    require(requested!=expected,'No change requested')
    require(digest(s['source'])==s['source_sha'],'Source changed since authorization; no edit allowed')
    require(not s['out'].exists(),'The authorized derivative path is already used')
    log=invoke([blender(),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1',
                '-P',ROOT/'examples/quality_intake/edit_native.py','--',
                s['source'],s['out'],s['light'],s['source_sha'],expected,requested],45)
    result=read(s['out']/'readback.json')
    require(digest(s['source'])==s['source_sha'] and result['derivative_sha256']==digest(s['out']/'Derivative.blend'),
            'Source or saved output changed during correction')
    (s['out']/'native.log').write_text(log,encoding='utf-8')
    return result
