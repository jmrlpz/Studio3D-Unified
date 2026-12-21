"""Non-overwriting skills-only installer; no network or config modifications."""
import argparse, shutil, sys
from pathlib import Path

GROUPS = {
    'core': set(),
    'workshop': {p.name for p in (Path(__file__).resolve().parent/'plugins/studio3d-workshop/skills').glob('studio3d-*')},
    'studio': {'material-engineering','lighting-engineering','cinematic-direction','physical-simulation',
               'environment-design','engine-integration','visual-validation','volumetric-rendering','temporal-stability'},
    'review': {'visual-validation','temporal-stability','gpu-optimization','release-engineering'},
    'prompt': {'universal-prompting','prompt-efficiency'},
}

def linked(p):
    return p.is_symlink() or (hasattr(p,'is_junction') and p.is_junction())

def contents(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--scope',choices=['user','project'],required=True); p.add_argument('--project'); p.add_argument('--core-only',action='store_true'); p.add_argument('--dry-run',action='store_true'); p.add_argument('--profile',choices=['all',*GROUPS],default='all')
    a=p.parse_args()
    if a.core_only:
        if a.profile not in ('all','core'): p.error('Choose --core-only or --profile')
        a.profile='core'
    if a.scope=='project' and not a.project: p.error('--project required for project scope')
    root=Path(a.project).expanduser().resolve() if a.scope=='project' else Path.home()
    if not root.is_dir(): p.error('Project or home directory must exist')
    dest=root/'.agents'/'skills'; src=Path(__file__).resolve().parent/'plugins'/'studio3d-workshop'/'skills'
    if any(linked(x) for x in (root/'.agents',dest)): p.error('Symlink destination refused')
    pending=[]; conflicts=[]
    for skill in sorted(src.iterdir()):
        if a.profile!='all' and skill.name not in GROUPS[a.profile]|{'photorealism'}: continue
        if linked(skill) or any(linked(x) for x in skill.rglob('*')): p.error('Linked source refused')
        if not (skill/'SKILL.md').is_file(): continue
        target=dest/skill.name
        if linked(target):
            if target.resolve()==skill.resolve():
                print('Already linked:',target)
                continue
            conflicts.append(str(target))
            continue
        if target.exists():
            if target.is_dir() and not any(linked(x) for x in target.rglob('*')) and contents(skill)==contents(target): print('Identical, skip:',target)
            else: conflicts.append(str(target))
        else: pending.append((skill,target))
    if conflicts: print('Conflicts; nothing copied:\n'+'\n'.join(conflicts),file=sys.stderr); return 2
    for skill,target in pending:
        print('Would copy:' if a.dry_run else 'Copy:',target)
        if not a.dry_run: shutil.copytree(skill,target,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    print('Dry run only.' if a.dry_run else 'Restart Codex and select the skill.'); return 0
if __name__=='__main__': sys.exit(main())
