"""Offline technical operators. Fixed contracts; no plugins, caller commands or network."""
import contextlib
from dataclasses import dataclass

from importlib import import_module
import ntpath
import os
from pathlib import Path, PureWindowsPath
import re
import stat

from .base import ROOT, Missing, digest, encode, parse, require, serial, stamp

PROTOCOL = 'studio3d.tech.v1'
REQUEST_BYTES, RECEIPT_BYTES = 1 << 20, 8 << 20
MAX_ENTRIES, MAX_EVIDENCE_BYTES = 512, 512 << 20


@dataclass(frozen=True)
class Operator:
    entry: str
    mode: str
    applies: str
    excludes: str
    keywords: tuple
    example: str
    needs: tuple
    proceed: tuple


# A checked-in registry, not a path supplied by the caller. Import only on actual run.
OPS = {
    'materials': Operator('fit', 'json',
        'Fit calibrated measured reflectance observations to a bounded material model.',
        'Not material recognition from arbitrary RGB art, texture synthesis or a scene edit.',
        ('roughness','waxy highlight','dielectric','index of refraction','specular','reflectance','swatch'),
        'examples/tech_materials/request.json',
        ('Known scene-linear reflectance card, light/view directions and repeat tolerance.',
         'At least four diverse training shots and two genuinely independent withheld shots.'),
        ('accepted',)),
    'geometry': Operator('run', 'files',
        'Fit labeled vertices of one named edit group on a trusted static native mesh, '
        'using at least two calibrated training cameras and a separate holdout.',
        'No unknown camera fit, existing shape keys, animated/modifier stacks or topology reconstruction.',
        ('deform','deformation','shape key','geometry','mismatched silhouette','landmark','landmarks','mesh fit'),
        'examples/tech_geometry/request.json',
        ('Trusted .blend with a static single-user cage and named edit group with protected vertices.',
         'Labeled pixels in at least two calibrated cameras, plus a separate witness with parallax.'),
        ('accepted',)),
    'optics': Operator('diagnose', 'json',
        'Diagnose calibrated perspective depth of field from independent linear-PSF depth/blur measurements.',
        'Not blind focus estimation from a graded beauty frame or a general lens calibration.',
        ('blur','bokeh','focus','aperture','dof','depth of field','f number','psf'),
        'examples/tech_optics/native-request.json',
        ('Fixed perspective intrinsics, known axial depths, linear circular-PSF diameters and tolerance.',
         'At least four training probes that resolve both sides and two independent withheld probes.'),
        ('recommended',)),
    'environment': Operator('run', 'files',
        'Place instances of one named prototype on a trusted native terrain, subject to placement guards.',
        'Not an asset generator, remote vegetation library or aesthetic certification.',
        ('scatter','vegetation','floating plants','foliage','basal contact','plinth','soil cover','floating soil'),
        'examples/tech_environment/request.json',
        ('Trusted .blend, named terrain and static prototype, real basal vertices, spacing and exclusion limits.',
         'If the terrain/backing intersections are the problem, fix support before scattering.'),
        ('complete',)),
    'dynamics': Operator('run', 'files',
        'Evaluate a bounded motion fixture, optionally baking the native result for inspection.',
        'Not an unrestricted physics engine or a guarantee of interactivity or temporal realism.',
        ('loop','seam','kinematic','stutter','speed cap','motion samples','animation continuity','subframe','fixed step'),
        'examples/tech_dynamics/lift.json',
        ('Known tick rate, integer playback cadence, periodic keys and independent held-out positions.',
         'Declared speed/acceleration limits, optional named event ticks and native bake only on opt-in.'),
        ('pass',)),
}


def _local(p):
    """Fail before file access on URLs, UNC, Windows devices, ADS and path traversal."""
    require(p is not None, 'Provide a local path')
    s = os.fspath(p)
    win = PureWindowsPath(s)
    require(s and '\x00' not in s and not s.startswith(('\\\\','//')) and
            not win.drive.startswith('\\\\') and '..' not in win.parts and
            not (win.drive and not win.root) and
            ':' not in s[len(win.drive):] and not any(
                part.endswith((' ','.')) or ntpath.isreserved(part)
                for part in win.parts if part != win.anchor), 'Use an ordinary local path (no URLs, shares, devices or ..)')
    p = Path(s).absolute()
    if os.name == 'nt':
        import ctypes
        require(ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (0,1,4),
                'Remote or unknown drives are not supported')
    for node in [*reversed(p.parents), p]:
        require(not node.is_symlink() and not node.is_junction(), 'Linked paths are not supported: '+str(node))
    return p


def _load(p, cap):
    p = _local(p)
    require(p.suffix.lower() == '.json' and p.is_file(), 'Expected a local .json file: '+str(p))
    with p.open('rb') as fh:
        raw = fh.read(cap + 1)
    require(len(raw) <= cap, f'{p.name} exceeds the {cap}-byte input limit')
    try:
        data = parse(raw.decode('utf-8-sig'))
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError('Invalid finite UTF-8 JSON in '+p.name+': '+str(exc)[:200]) from exc
    require(isinstance(data,dict), p.name+' must contain an object')
    return data


def _paths(name):
    return (ROOT/'schemas'/f'tech-{name}.v1.json', ROOT/'studio3d'/f'tech_{name}.py')


def _row(name):
    op = OPS[name]
    schema, impl = _paths(name)
    present = {'schema':schema.is_file(), 'implementation':impl.is_file()}
    row = dict(operator=name, mode=op.mode, native_option=name=='dynamics',
                applicability=op.applies, unsupported=op.excludes,
                schema_path='schemas/'+schema.name, entrypoint=f'studio3d.tech_{name}:{op.entry}',
                evidence_needed=list(op.needs),
                files_present=present, availability='present_unprobed' if all(present.values()) else 'incomplete')
    if name=='environment':
        row['related_workflow']={'problem':'A level plinth pierces graded terrain or leaves the bed floating.',
            'read':'examples/tech_integrated/README.md','entry':'python -B examples/tech_integrated/run.py --support-demo --out NEW'}
    return row


def _starter(name):
    op=OPS[name]
    has_example=(ROOT/op.example).is_file()
    sample=op.example if has_example else 'REQUEST.json'
    return dict(example_request=op.example if has_example else None,guide=f'docs/tech-{name}.md',
                example_validate_args=['tech','validate',name,'--request',sample],
                example_run_args=['tech','run',name,'--request',sample]+(['--out','NEW_DIR'] if op.mode=='files' else []),
                required_to_run=['--request']+(['--out NEW_DIR'] if op.mode=='files' else []),
                inspect='Proceed only on the listed result.status; exit 0 or executed is not a passing guard.',
                proceed_status=list(op.proceed))


def _query(words):
    require(type(words) is str and 1<=len(words)<=240 and words.strip() and words.isprintable(),
            'Use a printable symptom or task query (1–240 characters)')
    clean=' '+' '.join(re.findall(r'\w+',words.casefold()))+' '
    hits=[]
    for name,o in OPS.items():
        matches=[p for p in o.keywords if (' '+p+' ') in clean]
        if matches:
            row=dict(**_row(name),matched_terms=matches,describe_args=['tech','describe',name])
            if name=='environment' and set(matches)&{'plinth','soil cover','floating soil'}:
                row['first_action']='Read related_workflow and diagnose the bed first; do not run the scatter operator for this symptom.'
            hits.append(row)
    # A phrase match ranks ahead of single words; no execution/confidence is implied.
    hits.sort(key=lambda row:(-max(t.count(' ') for t in row['matched_terms']),
                             -len(row['matched_terms']),row['operator']))
    return dict(protocol=PROTOCOL,operators=hits,probed=False,executed=False,
                status='suggested_not_assessed' if hits else 'no_guarded_match',
                instructions=('Read applicability and acquisition requirements before preparing the request.'
                              if hits else 'Do not infer settings or create a fake request. See docs/tech-integration.md, or use native inspection.'))


def _schema(name):
    p, _ = _paths(name)
    if not p.is_file():
        raise Missing(f'{name} request schema is not installed; expected schemas/{p.name}')
    schema = _load(p, REQUEST_BYTES)
    # These are repository contracts, not caller-provided schemas. No external references
    # should be resolved, even accidentally, during an offline structural check.
    def scan(v):
        if isinstance(v, dict):
            for k, child in v.items():
                if k in ('$ref','$dynamicRef','$recursiveRef'):
                    require(isinstance(child,str) and child.startswith('#'),
                            'External schema references are not supported: '+p.name)
                scan(child)
        elif isinstance(v, list):
            for child in v: scan(child)
    scan(schema)
    require(schema.get('type')=='object' and schema.get('additionalProperties') is False,
            p.name+' must be a closed object contract')
    return schema


def _validate(schema, req, name):
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise Missing('Use the prepared Studio3D Python runtime (missing jsonschema)') from exc
    err = next(Draft202012Validator(schema).iter_errors(req), None)
    if err:
        raise ValueError(f'{name} request at {err.json_path}: {err.message[:240]}; see tech describe {name}')


def _files(folder):
    """Hash a bounded explicit artifact tree. Never open a pathname stored in a receipt."""
    require(folder.is_dir(), 'Expected an existing derivative directory: '+str(folder))
    found, count, total = {}, 0, 0

    def walk(current, depth):
        nonlocal count, total
        require(depth <= 12,'Receipt tree exceeds depth limit (12)')
        for p in current.iterdir():
            count += 1
            require(count <= MAX_ENTRIES,'Receipt tree exceeds entry limit (512)')
            require(not p.is_symlink() and not p.is_junction(), 'Linked artifact cannot be attested: '+p.name)
            info = p.stat(follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                walk(p,depth+1)
            else:
                require(stat.S_ISREG(info.st_mode), 'Not a regular artifact: '+p.name)
                total += info.st_size
                require(total <= MAX_EVIDENCE_BYTES,'Receipt tree exceeds 512 MiB; use the native lane evidence')
                found[p.relative_to(folder).as_posix()] = {'bytes':info.st_size,'sha256':digest(p)}
    walk(folder,0)
    return dict(sorted(found.items()))


def _fresh(p):
    p = _local(p)
    require(p.parent.is_dir() and not p.exists(),'Choose a new path in an existing directory: '+str(p))
    return p


def dispatch(action, operator=None, *, request=None, out=None, receipt=None, native=False, dry_run=False, query=None):
    """Return JSON-compatible reports; held/rejected lane decisions remain intact in result."""
    require(action in ('brief','list','describe','validate','run','verify'),'Unknown tech action')
    require(type(native) is bool and type(dry_run) is bool,'Flags must be booleans')
    if action=='brief':
        require(all(x is None for x in (operator,request,out,receipt)) and not native,'tech brief takes only an optional --query')
        from .native_first import brief
        return brief(query)
    if action == 'list':
        require(all(x is None for x in (operator,request,out,receipt)) and not native,'tech list takes no operator or files')
        if query is not None: return _query(query)
        return dict(protocol=PROTOCOL,operators=[_row(n) for n in OPS],probed=False)
    require(query is None,'--query is only valid for tech list')
    require(operator in OPS, 'Choose an operator from tech list: '+', '.join(OPS))
    op = OPS[operator]
    if action == 'describe':
        require(all(x is None for x in (request,out,receipt)) and not native,'tech describe takes only an operator')
        row = _row(operator)
        return dict(protocol=PROTOCOL,**row,starter=_starter(operator),
                    request_schema=_schema(operator) if row['files_present']['schema'] else None)
    require(request is not None, 'Pass --request FILE.json')
    require(not native or (operator=='dynamics' and action in ('run','verify')),'--native is only valid for dynamics run/verify')
    require(not dry_run or action!='verify','verify is already read-only; omit --dry-run')
    if action=='validate':
        require(out is None and receipt is None,'tech validate takes no output or receipt')
    if op.mode=='json':
        require(out is None,'This JSON-only operator takes no --out; use --receipt to retain evidence')
    if action=='verify':
        require(receipt is not None,'Pass --receipt FILE.json from the original run')
    req_file = _local(request)
    req = _load(req_file, REQUEST_BYTES)
    schema = _schema(operator)
    _validate(schema, req, operator)
    header = dict(protocol=PROTOCOL,operator=operator,request_sha256=stamp(req),schema_sha256=stamp(schema),native=native)
    folder = None
    if out is not None:
        folder = _local(out) if action=='verify' else _fresh(out)
    elif op.mode=='files' and action in ('run','verify') and not dry_run:
        raise ValueError('Pass --out '+('the original output directory' if action=='verify' else 'a new derivative directory'))
    target = None
    if receipt is not None:
        target = _local(receipt) if action=='verify' else _fresh(receipt)
        require(target.suffix.lower()=='.json','Use a .json receipt')
        require(folder is None or not target.is_relative_to(folder),'Store the receipt outside the derivative directory')
    if action=='validate' or dry_run:
        return dict(**header,status='structurally_valid',executed=False,writes=0,
                    availability=_row(operator)['availability'],
                    validation_scope='request schema only; runtime semantic, asset and quality guards not run',
                    untested_evidence_requirements=list(op.needs),next_required_flags=_starter(operator)['required_to_run'],
                    proceed_status=list(op.proceed))

    _, impl = _paths(operator)
    if not impl.is_file(): raise Missing(f'{operator} implementation is not installed; expected studio3d/{impl.name}')
    header['implementation_sha256'] = digest(_local(impl))
    if action=='verify':
        record = _load(target, RECEIPT_BYTES)
        artifacts = _files(folder) if folder is not None else {}
        require(set(record)==set(header)|{'status','result','result_sha256','artifacts'},
                'Unexpected receipt fields; use a receipt from tech run')
        for k, expected in {**header,'status':'executed','result_sha256':stamp(record['result'])}.items():
            require(record[k]==expected, f'Receipt mismatch: {k}')
        require(isinstance(record['artifacts'],dict),'Invalid artifact inventory')
        changed = sorted(k for k in set(record['artifacts'])|set(artifacts) if record['artifacts'].get(k)!=artifacts.get(k))
        require(not changed,'Artifact changed, missing or added: '+', '.join(changed[:4]))
        return dict(**header,status='integrity_matched',result_sha256=record['result_sha256'],
                    artifacts_verified=len(artifacts),reexecuted=False)

    try:
        module = import_module('.tech_'+operator,__package__)
    except ImportError as exc:
        raise Missing(f'{operator} implementation or local dependency unavailable: {exc}') from exc
    handler = getattr(module,op.entry,None)
    if not callable(handler): raise Missing(f'{operator} implementation lacks callable {op.entry}')
    lock = serial() if operator in ('environment','geometry') or native else contextlib.nullcontext()
    with lock:
        if op.mode=='json':
            result = handler(req)
        elif operator=='dynamics':
            result = handler(req_file,folder,native=native)
        else:
            result = handler(req_file,folder)
    require(isinstance(result,dict),'Technical operator must return a JSON object')
    report = dict(**header,status='executed',result_sha256=stamp(result),result=result)
    if target is not None:
        report['artifacts'] = _files(folder) if folder is not None else {}
        payload = (encode(report)+'\n').encode('utf-8')
        require(len(payload)<=RECEIPT_BYTES,'Result exceeds receipt size limit; original outputs retained')
        with target.open('xb') as fh:
            fh.write(payload)
    return report
