"""Local provenance for checkouts and pinned portable runtimes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from .base import ROOT, VERSION, blender, digest

SKILLS = ROOT/'plugins/studio3d-workshop/skills'
RECEIPT = ROOT/'runtime-manifest.json'


def files(root=ROOT):
    paths = []
    for name in ('studio3d', 'plugins', 'adapters', 'operators', 'schemas', 'examples/quality_intake'):
        paths.extend((root/name).rglob('*'))
    paths.extend(root/name for name in ('pdev.py','studio3d.cmd','studio3d.ps1','studio3d.sh',
                                        'requirements.lock','package-lock.json','tools.lock.json'))
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(paths)
            if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}


def fingerprint(entries):
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()


def git(*args):
    if not (ROOT/'.git').exists():
        return None
    try:
        return subprocess.check_output(['git','--no-optional-locks','-C',str(ROOT),*args],
                                       text=True, stderr=subprocess.DEVNULL, timeout=8).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def public_identity():
    entries = files()
    receipt = json.loads(RECEIPT.read_text()) if RECEIPT.exists() else None
    head = git('rev-parse','HEAD')
    if receipt is not None and (receipt['files'] != entries or
                                (head and receipt['checkpoint'] != head)):
        raise ValueError('Runtime manifest mismatch')
    return dict(version=VERSION, checkpoint=head or (receipt or {}).get('checkpoint'),
                runtime_sha256=fingerprint(entries), files=len(entries),
                manifest='matched' if receipt is not None else 'unsealed')


def guard_runtime():
    pin = os.getenv('STUDIO3D_EXPECT_RUNTIME')
    if pin or RECEIPT.exists():
        try:
            info = public_identity()
        except (OSError, KeyError, TypeError, ValueError) as exc:
            raise SystemExit('Invalid runtime manifest') from exc
        if pin and pin != info['runtime_sha256']:
            raise SystemExit('Wrong Studio3D runtime')


def identity():
    from .mcp import TOOLS
    import studio3d
    info = public_identity()
    exe = blender()
    try:
        version = subprocess.check_output([exe,'--version'],text=True,timeout=10).splitlines()[0]
    except (IndexError,OSError,subprocess.SubprocessError):
        version = None
    installed = Path.home()/'.agents/skills'
    return dict(**info, root=str(ROOT), package=studio3d.__file__,
                branch=git('branch','--show-current'), changes=git('status','--porcelain'),
                python=sys.executable, python_version=sys.version, prefix=sys.prefix,
                blender=exe, blender_version=version, mcp=sorted(TOOLS),
                pdev=str(SKILLS/'photorealism/scripts/pdev.py'),
                skills={p.name: (installed/p.name).resolve()==p.resolve()
                        for p in sorted(SKILLS.iterdir()) if (p/'SKILL.md').is_file()},
                manifest_path=str(RECEIPT) if RECEIPT.exists() else None)
