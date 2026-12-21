"""Guided capture to editable product shot. Only stage our own measured envelope."""
import shutil
import time
from types import SimpleNamespace

from . import outline,finish,continuity
from .base import ROOT,blender,invoke,read,write,require,root_dir,digest


def cached_shape(folder,video,height):
    from .base import path
    receipt=read(path(folder,'report.json'))
    shape=path(folder,'shape.json')
    require(receipt.get('status') in ('measured','review') and receipt.get('height_m')==height
            and receipt.get('sources')==[digest(video)] and receipt.get('cache')==dict(
                shape=digest(shape),frames=digest(path(folder,'frames.json')),
                implementation=digest(ROOT/'studio3d/outline.py')),
            'Changed video, height, operator or measurement. Omit --capture for a fresh decode.')
    return receipt,read(shape)


def run(a):
    start=time.perf_counter()
    out=root_dir(a.out)
    require(not out.exists(),'Choose a new output folder')
    report=dict(status='plan',style=a.style,adopted=[],max_renders=37 if a.plates else 8,
        uncertainty='Convex sections and assumed flat caps. Display color is light dependent. Furniture and styling are invented.',
        next='Review raw masks and verify the contact, finish and moving reflections.')
    if a.dry_run:
        return report
    out.mkdir(parents=True)

    def native(script,*args):
        log=invoke([blender(),'-b','--factory-startup','--disable-autoexec','-t','4','--python-exit-code','1',
                    '-P',ROOT/'adapters'/script,'--',*args],300)
        (out/(script+'.log')).write_text(log,encoding='utf8')

    try:
        if a.capture:
            folder=root_dir(a.capture)
            result,shape=cached_shape(folder,root_dir(a.input),a.height_m)
            report['cached_capture']=str(folder)
        else:
            result=outline.run(SimpleNamespace(video=a.input,out=out/'capture',height_m=a.height_m,
                                               measure=True,dry_run=False))
            if isinstance(result,tuple):
                raise ValueError(result[1]['next'])
            shape=read(out/'capture/shape.json')
        report['max_projection_error_px']=result['max_projection_error_px']
        write(out/'shape.json',shape|dict(style=a.style))
        native('outline_native.py',out,'stage')
        selected=out/'source.blend'
        report['adopted']=['measured envelope',a.style,'area lighting','camera arc']
        report['fit_renders']=0
        if a.plates:
            folder=root_dir(a.plates)
            doc=dict(object='Envelope',train=[1,5],hold=[3,8],source='source.blend',mask=True,solver='local')
            for i in doc['train']+doc['hold']:
                for prefix in ('','mask-'):
                    p=folder/f'{prefix}{i}.png'
                    require(p.is_file() and p.stat().st_size<=16*1024**2,'Supply registered PNGs and masks for 1,3,5,8')
                    shutil.copyfile(p,out/p.name)
            write(out/'request.json',doc)
            finish.run(SimpleNamespace(request=out/'request.json',out=out/'fit',dry_run=False,reuse=False))
            fit=read(out/'fit/report.json')
            report['fit_renders']=sum(x['renders'] for x in fit.get('costs',{}).values())
            report['fit']=dict(status=fit['status'],next=fit['next'],worst=fit.get('ranked',[None])[0],
                               sockets=fit.get('selected'))
            if fit['adopted']:
                selected=out/'fit/selected.blend'
                report['adopted'].append('object material')
        shutil.copyfile(selected,out/'selected.blend')
        require(digest(selected)==digest(out/'selected.blend'),'Copy mismatch')
        native('stage_preview.py',out)
        report['native']=read(out/'reopened.json')
        report['preview_renders']=8
        invoke(['ffmpeg','-v','error','-framerate','12','-start_number','1','-i',out/'view-%d.png',
                '-pix_fmt','yuv420p','-crf','15',out/'preview.mp4'])
        check=continuity.run(SimpleNamespace(clip=out/'preview.mp4',out=out/'motion',basic=True,dry_run=False))
        report['motion']=dict(peak=check['peak'],next=check['next'],coordinates=check['coordinates'])
        report['status']='review'
        if a.plates and not fit['adopted']:
            report.update(status='fallback',next=fit['next'])
    except Exception as exc:
        report.update(status='hold',next=str(exc)[-1000:])
    report['seconds']=time.perf_counter()-start
    write(out/'report.json',report)
    return report if report['status']=='review' else (1,report)
