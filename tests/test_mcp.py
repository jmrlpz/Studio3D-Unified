import subprocess,sys,unittest
from studio3d.base import parse,encode
from studio3d.mcp import handle

class Protocol(unittest.TestCase):
    def test_mcp(self):
        rows=[dict(jsonrpc='2.0',id=i,method=k,params=p) for i,(k,p) in enumerate([
            ('initialize',{}),('tools/list',{}),('tools/call',dict(name='calculate',arguments=dict(operation='join',args=[12,0,0,1]))),
            ('tools/call',dict(name='shell')),('tools/call',dict(name='lookup',arguments=dict(query='landing gap')))])]
        lines=''.join(encode(m)+'\n' for m in rows)
        actual=subprocess.run([sys.executable,'-m','studio3d','mcp'],input=lines,capture_output=True,text=True,timeout=15,check=True)
        result=[parse(x) for x in actual.stdout.splitlines()]
        self.assertEqual(len(result),5)
        self.assertEqual(parse(result[2]['result']['content'][0]['text'])['dz_m'],-.012)
        self.assertEqual(result[3]['error']['code'],-32602)
        self.assertIn('construction',result[4]['result']['content'][0]['text'])
