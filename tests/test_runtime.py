import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studio3d import runtime
from studio3d.mcp import handle


class Identity(unittest.TestCase):
    def test_profile(self):
        tools = handle(dict(id=1,method='tools/list'))['result']['tools']
        self.assertEqual({t['name'] for t in tools},
                         {'lookup','calculate','fit_plan','operators','native_brief','runtime_info'})
        for name,args in [('native_brief',dict(query='floating plants')),('runtime_info',{})]:
            r = handle(dict(id=2,method='tools/call',params=dict(name=name,arguments=args)))
            self.assertFalse(r['result']['isError'])
            self.assertNotIn(str(runtime.ROOT),str(r))

    def test_pin(self):
        with patch.dict(os.environ,STUDIO3D_EXPECT_RUNTIME='wrong'):
            with self.assertRaises(SystemExit):
                runtime.guard_runtime()

    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'runtime-manifest.json'
            path.write_text(json.dumps(dict(checkpoint='portable',files=runtime.files())))
            with patch.object(runtime,'RECEIPT',path),patch.object(runtime,'git',return_value=None):
                self.assertEqual(runtime.public_identity()['manifest'],'matched')
                path.write_text('{"files":{}}')
                with self.assertRaises(SystemExit):
                    runtime.guard_runtime()
