"""Make a portable screenshot gallery for a manual visual review."""
from pathlib import Path
from base64 import b64encode
import re
import textwrap

root = Path('work/screens')
views = sorted(root.glob('*.png'))
if not views:
    raise SystemExit('Run the browser tests first')
print('<!doctype html><html lang="en"><meta charset="utf-8">')
print('<meta name="viewport" content="width=device-width,initial-scale=1">')
print('<title>RoundProof browser checks</title>')
print('<style>body{background:#222225;color:white;font:16px system-ui;max-width:1440px;margin:auto;padding:1rem}'
      'img{max-width:100%;height:auto;display:block}figure{margin:2rem auto}figcaption{padding:1rem 0}</style>')
print('<h1>RoundProof browser checks</h1>')
for path in views:
    if not re.fullmatch(r'[a-z]+-\d+\.png', path.name):
        raise SystemExit('Unexpected screenshot name')
    label = path.stem.replace('-', ' · ') + ' px'
    print(f'<figure><figcaption>{label}</figcaption>')
    print(f'<img alt="{label}" src="data:image/png;base64,')
    print('\n'.join(textwrap.wrap(b64encode(path.read_bytes()).decode(), 4096)))
    print('"></figure>')
print('</html>')
