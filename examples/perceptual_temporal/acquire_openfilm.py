"""Optional network acquisition for previously unseen cinematic transfer. Downloads only with explicit execution."""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess,tempfile,urllib.request,zipfile

URL='https://download.blender.org/peach/bigbuckbunny_movies/BigBuckBunny_320x180.mp4.zip'
LIC='https://peach.blender.org/about/'
LIMIT=80*1024*1024

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def get(out):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=out) as td:
        tmp=Path(td);z=tmp/'archive';video=tmp/'movie.mp4'
        with urllib.request.urlopen(URL,timeout=30) as r,z.open('xb') as f:
            while block:=r.read(1<<18):
                if f.tell()+len(block)>LIMIT:raise ValueError('Archive exceeds 80MiB.')
                f.write(block)
        with zipfile.ZipFile(z) as archive:
            candidates=[q for q in archive.infolist() if q.filename.lower().endswith('.mp4') and not q.filename.startswith('__MACOSX') and q.file_size<=LIMIT]
            if len(candidates)!=1:raise ValueError('Expected a single bounded film file.')
            with archive.open(candidates[0]) as r,video.open('xb') as f:shutil.copyfileobj(r,f)
        subprocess.run(['ffmpeg','-loglevel','error','-nostdin','-threads','2','-ss','92','-i',str(video),
                        '-map','0:v:0','-t','4','-an','-threads','2','-crf','16','-c:v','libx264','-pix_fmt','yuv420p','-n',str(out/'clip.mp4')],check=True)
        info=dict(source=URL,attribution='(c) copyright 2008, Blender Foundation / www.bigbuckbunny.org',license='CC BY 3.0',
                  license_url=LIC,original_zip_sha256=sha(z),original_movie_sha256=sha(video),
                  transformation='92.0–96.0 seconds only; mute, local re-encode. No submitted model or participant data.',excerpt_sha256=sha(out/'clip.mp4'))
    (out/'ATTRIBUTION.json').write_text(json.dumps(info,indent=2),encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);get(p.parse_args().out)
