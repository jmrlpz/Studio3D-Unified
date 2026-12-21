"""Verify local assets or restore them from the preserved local Git history."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restore-from', type=Path, metavar='RECOVERY_REPOSITORY')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root/'docs/local-resources.json').read_text(encoding='utf8'))
    missing = []
    for name, record in manifest['files'].items():
        target = root/name
        if not target.resolve().is_relative_to(root):
            parser.exit(1, f'Resource resolves outside the checkout: {name}\n')
        if not target.exists() and args.restore_from:
            data = subprocess.check_output([
                'git', '-C', str(args.restore_from), 'show', f"{manifest['source']}:{name}",
            ])
            if hashlib.sha256(data).hexdigest() != record['sha256']:
                parser.exit(1, f'Recovery digest mismatch: {name}\n')
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(data)
        if not target.is_file():
            missing.append(name)
            continue
        with target.open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != record['sha256']:
            parser.exit(1, f'Local digest mismatch: {name}\n')
    if missing:
        parser.exit(1, 'Missing local resources:\n'+'\n'.join(missing)+'\n')
    print(f"Verified {len(manifest['files'])} local resources")


if __name__ == '__main__':
    main()
