"""Compact native-first task intake; no external calls or operator execution."""
import re

from .base import require

PATH='docs/native-first.md'


def brief(symptom=None):
    if symptom is not None:
        require(type(symptom) is str and 1<=len(symptom)<=160 and symptom.strip() and symptom.isprintable(),
                'Use one printable symptom (1–160 characters)')
    text=' '+' '.join(re.findall(r'\w+',(symptom or '').casefold()))+' '
    cues=[
        ('protected background','compare','Check matched captures and compare the target and protected crops separately.'),
        ('matched crops','compare','Check matched captures and compare the target and protected crops separately.'),
        ('plinth','support','Prove negative cover/positive gap in the evaluated scene before correcting it.'),
        ('soil cover','support','Prove negative cover/positive gap in the evaluated scene before correcting it.'),
        ('wrong roughness channel','orm','Check packed green roughness in noncolor space; preserve shared image consumers.'),
        ('coded landmarks','geometry','Use labeled, calibrated pixels and a separate protected view.'),
        ('measured aperture blur','optics','Provide known axial depths, intrinsics and independent linear-PSF probes.'),
        ('wrong export cadence','dynamics','Compare exact rational rate and decoded timestamps; use the native-first delivery runbook.'),
        ('floating plants','environment','Check actual basal support and clearance, not one origin or a pretty contact shadow.'),
    ]
    matches={op:advice for phrase,op,advice in cues if ' '+phrase+' ' in text}
    recommendation=None
    if len(matches)==1:
        op,advice=next(iter(matches.items()))
        guides={'compare':'docs/visual-direction.md','support':'docs/tech-support.md','dynamics':'docs/tech-delivery.md',
                'orm':'docs/tech-materials-workflow.md'}
        recommendation=dict(evidence=advice,next=(['read',guides[op]] if op in guides else ['tech','describe',op]))
    return dict(status='native_first',runbook=PATH,executed=False,
        steps=[
            'Author freely in Blender; match scale, view, exposure and visible physical construction.',
            'Render the main view and an unobstructed alternate. Pick one consequential visual defect.',
            'Keep a baseline. Change the suspected cause on a copy; compare matched crops and reopen the edit.',
        ],
        optional=recommendation,
        stop='No matching evidence? Stay native. A passing diagnostic is not artistic approval.')
