import json
import subprocess
import sys
import unittest

from studio3d.base import ROOT


class TestNativeFirst(unittest.TestCase):
    def run_cli(self,*args):
        r=subprocess.run([sys.executable,'-B','-m','studio3d','tech','brief','--json',*args],cwd=ROOT,
                         capture_output=True,text=True,check=True,timeout=12)
        self.assertLess(len(r.stdout.encode()),1050)
        self.assertTrue((ROOT/'docs/native-first.md').is_file())
        return json.loads(r.stdout)

    def test_new_operator_discovery_path(self):
        basic=self.run_cli()
        self.assertFalse(basic['executed'])
        self.assertIsNone(basic['optional'])
        self.assertEqual(self.run_cli('--query','coded landmarks on calibrated plates')['optional']['next'],
                         ['tech','describe','geometry'])
        self.assertEqual(self.run_cli('--query','the plinth pierces soil cover')['optional']['next'],
                         ['read','docs/tech-support.md'])
        self.assertEqual(self.run_cli('--query','wrong roughness channel')['optional']['next'],
                         ['read','docs/tech-materials-workflow.md'])
        self.assertIsNone(self.run_cli('--query','image looks synthetic')['optional'])
        self.assertIsNone(self.run_cli('--query','floating plants and coded landmarks')['optional'])
