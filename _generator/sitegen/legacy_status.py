#!/usr/bin/env python3
"""Write a v1-format copy of ft/status.js (one entry per province, no 'national'/'provinces' scopes) for the old Hark page.
Usage: python3 legacy_status.py [OUT]   (default /workspace/work/ft_status/status.js)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ftdata as F
out = sys.argv[1] if len(sys.argv) > 1 else '/workspace/work/ft_status/status.js'
idx = F.nodeload(os.environ.get('FT_DATA', '/workspace/work/ft_data') + '/ft-index.js', 'FT_INDEX')
st = F.nodeload(os.path.join(os.path.dirname(HERE), 'status.js'), 'FT_STATUS')
ents = []
for e in st['entries']:
    if e.get('scope') == 'university': continue   # the old page has no per-university view
    if e.get('scope') in ('national', 'provinces'):
        for p in F.provinces_of(e, idx['p']):
            x = {k: v for k, v in e.items() if k != 'provinces'}; x['scope'] = 'province'; x['province'] = p; ents.append(x)
    else:
        ents.append(e)
st['entries'] = ents
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, 'w').write('/* فردا تعطیله؟ — status data (v1 legacy copy for the old Hark page, generated from ft/status.js by sitegen/legacy_status.py) */\nwindow.FT_STATUS = ' + json.dumps(st, ensure_ascii=False, indent=1) + ';\n')
print(len(ents), 'entries ->', out)
