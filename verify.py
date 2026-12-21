"""Verify a pristine extracted PDev-style distribution before installation."""
import hashlib
from pathlib import Path
import sys


def verify(folder):
    root = Path(folder).resolve()
    receipt = root/'SHA256SUMS.txt'
    if receipt.is_symlink():
        raise ValueError('Linked receipt')
    expected = {}
    for line in receipt.read_text(encoding='utf8').splitlines():
        checksum, name = line.split('  ', 1)
        item = root/name
        if (not name or Path(name).is_absolute() or item.resolve() != item or
                not item.is_relative_to(root) or item in expected or item == receipt):
            raise ValueError('Invalid or repeated entry')
        expected[item] = checksum
    actual = set()
    for p in root.rglob('*'):
        if p.is_symlink() or p.is_junction():
            raise ValueError('Linked content')
        if p.is_file() and p != receipt:
            actual.add(p)
    if not expected or actual != set(expected):
        raise ValueError('Empty, missing or unlisted content')
    for p, checksum in expected.items():
        with p.open('rb') as stream:
            if hashlib.file_digest(stream,'sha256').hexdigest() != checksum:
                raise ValueError('Digest mismatch for '+str(p.relative_to(root)))
    return len(actual)


if __name__ == '__main__':
    print('Verified files', verify(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parent))
