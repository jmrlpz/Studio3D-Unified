"""Test the real installed MCP stdio interface of a short-lived scoped Blender session."""
import asyncio
from importlib.metadata import version
import json
from pathlib import Path
import sys
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from studio3d.base import digest, require, write
from studio3d.tech_mcp_intake import bind_roles


async def get(bridge,folder,subject,support):
    # This client only uses the installed MCP SDK with the vetted allowlisted wrapper.
    specs=StdioServerParameters(command=sys.executable,args=['-B',str(bridge/'studio_mcp.py')],cwd=bridge)
    total_start=perf_counter()
    async with stdio_client(specs) as (rx,tx):
        async with ClientSession(rx,tx) as session:
            t=perf_counter();init=await session.initialize();initialize=perf_counter()-t
            tl=(await session.list_tools()).tools
            tool_names=[tool.name for tool in tl]
            require(set(tool_names)=={'project_scene_info','project_scene_items'},'Not the expected read-only scope')
            async def call(name,args):
                t=perf_counter();result=await session.call_tool(name,args);seconds=perf_counter()-t
                require(not result.isError,'Scoped MCP call failed')
                r=result.structuredContent or json.loads(result.content[0].text)
                require(isinstance(r,dict) and not r.get('error'),'Scoped Blender did not answer the request')
                return r,seconds
            info,scene_seconds=await call('project_scene_info',{})
            timings={}
            roles={}
            for role,nm in [('subject',subject),('support',support)]:
                timings[role]=[]
                for _ in range(8):
                    reply,dt=await call('project_scene_items',dict(query=nm,limit=20))
                    timings[role].append(dt)
                roles[role]={'name':nm,'reply':reply}
    # No connection tokens, session markers, or absolute user paths are recorded.
    result=dict(mcp_sdk=version('mcp'),installed_package=version('mcp-for-blender'),
                mcp_protocol=init.protocolVersion,server=init.serverInfo.model_dump(),
                tools=[dict(name=t.name,inputSchema=t.inputSchema) for t in tl],
                summary=info,selections=roles,initialize_seconds=initialize,summary_seconds=scene_seconds,
                item_query_seconds=timings,client_end_to_end_seconds=perf_counter()-total_start)
    write(folder/'mcp-protocol.json',result)
    write(folder/'role-intake.json',bind_roles(info,roles,source_sha256=digest(folder/'Workshop.blend')))


if __name__=='__main__':
    d,out,subject,support=sys.argv[1:]
    asyncio.run(asyncio.wait_for(get(Path(d),Path(out),subject,support),timeout=25))
