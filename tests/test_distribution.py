import hashlib
from pathlib import Path
import tempfile
import unittest
from verify import verify


class Distribution(unittest.TestCase):
    def test_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            p = d/'example'
            p.write_bytes(b'abc')
            receipt = d/'SHA256SUMS.txt'
            row = hashlib.sha256(b'abc').hexdigest()+'  example\n'
            for invalid in ('',row*2,row.replace('example','../example')):
                receipt.write_text(invalid)
                with self.assertRaises(ValueError):
                    verify(d)
            receipt.write_text(row)
            self.assertEqual(verify(d),1)
            p.write_bytes(b'bad')
            with self.assertRaises(ValueError):
                verify(d)
            p.write_bytes(b'abc')
            (d/'extra').touch()
            with self.assertRaises(ValueError):
                verify(d)
