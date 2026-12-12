"""Emit one offline HTML document from the submitted RP1 records and CSVs."""
from pathlib import Path
import base64
import csv
import hashlib
import json
import sys
from urllib.parse import quote
from listing import listing

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from check import canonical, decode, need
from check_grid import lower_bound

def csv_rows(file):
    with (ROOT/'results'/file).open(newline='') as stream:
        return list(csv.DictReader(stream))

def database():
    kernels = {}
    for target in ('log1pmx','expm1mx'):
        for style in ('tight','sampled'):
            sub = 'proofs/tight' if style == 'tight' else 'proofs'
            for mode, mask in [('fast',15),('off',0)]:
                base = f'{sub}/{target}-{mode}'
                raw = (ROOT/(base+'.bin')).read_bytes()
                record = (ROOT/(base+'.json')).read_bytes()
                proof = json.loads(record)
                graph = decode(raw,target)
                need(record == canonical(proof) and proof['graph'] == graph, base)
                need(proof['sha256'] == hashlib.sha256(raw).hexdigest(), base)
                need(proof['target'] == target and proof['format'] == 'RP1' and
                     proof['abi'] == 'A64-LE-RN' and proof['lo'] == '38000000' and
                     proof['end'] == '38800000' and graph[1] == mask, base)
                need(len(proof['blocks']) == 32 and all(len(row)==5 for row in proof['blocks']))
                for slow, wrong, risks, error, margin in proof['blocks']:
                    need(0 <= wrong <= risks <= slow <= 2**18 and error >= 0 and margin > 0)
                if style == 'tight':
                    grid = (ROOT/sub/(target+'.grid')).read_bytes()
                    winner, radius = lower_bound(target, grid)
                    need(graph[2:4] == [radius, winner], base)
                kernels[f'{target}/{style}/{mode}'] = dict(
                    target=target,mode=mode,style=style,base=base,sha=proof['sha256'],
                    body=raw.hex(),record=record.decode('ascii'),blocks=proof['blocks'],
                    graph=graph[:3]+list(map(str,graph[3:])), **listing(raw))
    return dict(kernels=kernels,bench=csv_rows('bench-bound.csv'),cost=csv_rows('cost.csv'))

def build():
    data = json.dumps(database(),separators=(',',':'),sort_keys=True).replace('<',r'\u003c')
    template = (HERE/'template.html').read_text()
    font = (HERE/'font/public-sans.ttf').read_bytes()
    license_text = (HERE/'font/OFL.txt').read_text()
    icon = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" fill="none" stroke="#f5b45c" stroke-width="2.6">' + template.split('id="i-brand" viewBox="0 0 36 36">')[1].split('</symbol>')[0].replace('currentColor','#f5b45c') + '</svg>'
    for slot, source in [('STYLE',(HERE/'style.css').read_text()),('RECORDS',data),
                         ('FONT',base64.b64encode(font).decode('ascii')),('ICON',quote(icon,safe='')),
                         ('ARITHMETIC',(HERE/'arithmetic.js').read_text()),('APP',(HERE/'app.js').read_text())]:
        token = '<!--'+slot+'-->'
        need(template.count(token)==1, 'Missing template slot '+slot)
        template = template.replace(token,source)
    for kind, notice in [('code', (ROOT/'LICENSE').read_text()), ('font', license_text)]:
        need('</script' not in notice.lower(), 'invalid license text')
        license_tag = f'<script type="text/plain" id="{kind}-license">\n{notice}</script>\n'
        template = template.replace('</body>', license_tag + '</body>')
    return template.encode('utf-8')

if __name__=='__main__':
    if sys.argv[1:] == ['--data']:
        print(json.dumps(database(),separators=(',',':')))
    else:
        need(sys.argv[1:] in ([],['--check']), 'use --check or --data')
        result = build()
        dest = ROOT/'docs/index.html'
        if not sys.argv[1:]:
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(result)
        need(result == dest.read_bytes(),'stale explorer, run make explorer')
        print('PASS  eight certificate records, two grids and offline explorer',len(result),'bytes')
