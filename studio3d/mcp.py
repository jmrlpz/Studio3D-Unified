"""Optional read-only MCP stdio transport. Run via studio3d mcp."""
from .base import *
from .skills import route
from .calculations import calculate,catalog
from .contracts import obj,enum,S,Draft202012Validator

from .fit import plan as fit_plan
from .contracts import FIT

from .native_first import brief
from .runtime import public_identity

TOOLS={
    'native_brief':('Suggest optional native checks for one visible defect.',obj(query=S),lambda x:brief(x['query'])),
    'runtime_info':('Return source and interface identity without host paths.',obj(),lambda _:public_identity()),
    'fit_plan':('Validate a multiview fitting request and estimate its maximum native cost without reading paths.',FIT,fit_plan),
    'lookup':('Route a short 3D symptom to at most three procedures.',obj(query=S),lambda x:route(x['query'])),
    'operators':('Read positional calculator operand names.',obj(),lambda _:catalog()),
    'calculate':('Run one typed 3D calculation on public numeric inputs.',
        obj(operation=enum(*catalog()),args=dict(type='array',minItems=4,maxItems=7,items=dict(type='number'))),calculate)
}

def handle(m, tools=None):
    if tools is None:tools=TOOLS
    ident=m.get('id')
    method=m.get('method')
    if ident is None:return None
    def error(code,text):return dict(jsonrpc='2.0',id=ident,error=dict(code=code,message=text))
    if method=='initialize':
        result=dict(protocolVersion='2025-06-18',capabilities={'tools':{}},serverInfo=dict(name='studio3d',version=VERSION))
    elif method=='ping':result={}
    elif method=='tools/list':result=dict(tools=[dict(name=k,description=d,inputSchema=s) for k,(d,s,_) in tools.items()])
    elif method=='tools/call':
        params=m.get('params',{})
        key=params.get('name')
        args=params.get('arguments',{})
        if key not in tools:return error(-32602,'Unknown tool')
        _,schema,fn=tools[key]
        if not Draft202012Validator(schema).is_valid(args):return error(-32602,'Invalid arguments')
        try:result=dict(content=[dict(type='text',text=encode(fn(args)))],isError=False)
        except ValueError as e:result=dict(content=[dict(type='text',text=str(e))],isError=True)
    else:return error(-32601,'Unknown method')
    return dict(jsonrpc='2.0',id=ident,result=result)

def listen(tools=None):
    while line:=sys.stdin.buffer.readline(65537):
        if len(line)>65536:return 2
        try:r=handle(parse(line),tools)
        except (ValueError,TypeError,AttributeError):r=dict(jsonrpc='2.0',id=None,error=dict(code=-32700,message='Invalid request'))
        if r:print(encode(r),flush=True)
    return 0
