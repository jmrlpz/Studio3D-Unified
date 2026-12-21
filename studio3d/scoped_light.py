"""Explicit, separate local MCP profile for one trusted derivative."""
import argparse
from pathlib import Path
from . import mcp
from .quality_light_edit import scope, change


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key, kind in [('source',Path),('output',Path),('light',str),('minimum',float),('maximum',float)]:
        p.add_argument('--'+key,type=kind,required=True)
    a = p.parse_args()
    grant = scope(a.source,a.output,a.light,a.minimum,a.maximum)

    def edit(args):
        try:
            return change(grant, args['expected_w'], args['requested_w'])
        except Exception as exc:
            raise ValueError('Scoped edit refused. Check source, watts and unused destination locally.') from exc

    watts = dict(type='number',minimum=grant['low'],maximum=grant['high'])
    # This process owns only the fixed operation. Never register it in the discovery server.
    schema = mcp.obj(expected_w=watts,requested_w=watts)
    return mcp.listen({'stage_area_energy': ('Save a new derivative of the authorized AREA light.',schema,edit)})


if __name__ == '__main__':
    raise SystemExit(main())
