"""Build reproducible release files or check GitHub asset metadata. No network."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import time
from zipfile import ZIP_STORED, ZipFile, ZipInfo


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def git(*args):
    return subprocess.check_output(['git', *args])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(head, tag):
    """Use the Git tree, fixed UTC timestamps and uncompressed ZIP entries."""
    require(not git('status','--porcelain'), 'package from a clean checkout')
    date = time.gmtime(int(git('show','-s','--format=%ct',head)))[:6]
    tree = git('ls-tree','-rz',head).split(b'\0')[:-1]
    prefix = 'RoundProof-' + tag[1:]
    buf = io.BytesIO()
    sources = {}
    with ZipFile(buf, 'w', compression=ZIP_STORED) as archive:
        archive.comment = head.encode()
        for record in tree:
            meta, name = record.decode().split('\t',1)
            mode, kind, oid = meta.split()
            path = PurePosixPath(name)
            require(kind=='blob' and mode in ('100644','100755'), 'unsupported file '+name)
            require(not path.is_absolute() and not set(path.parts) & {
                '..','work','.stackplus-review','.git','.DS_Store','__pycache__'
            } and not any(p == '.env' or p.startswith('.env.') for p in path.parts),
                    'private or generated path '+name)
            require(not Path(name).is_symlink(), 'symlink '+name)
            body = Path(name).read_bytes()
            header = f'blob {len(body)}\0'.encode()
            require(hashlib.sha1(header+body).hexdigest()==oid, 'blob changed '+name)
            sources[name] = body
            item = ZipInfo(prefix+'/'+name, date)
            item.create_system = 3
            item.external_attr = int(mode,8) << 16
            archive.writestr(item,body)
    with ZipFile(buf) as check:
        require(check.testzip() is None and len(check.namelist())==len(tree),'ZIP integrity')
    assets = {prefix+'.zip':buf.getvalue(),
              'RoundProof-explorer.html':sources['docs/index.html'],
              'arxiv-source.tar.gz':sources['output/pdf/arxiv-source.tar.gz'],
              'core-math-roundproof.patch':sources['core-math-roundproof.patch'],
              'kernel-certificates.pdf':sources['output/pdf/kernel-certificates.pdf']}
    assets['SHA256SUMS'] = ''.join(f'{digest(data)}  {name}\n' for name,data in assets.items()).encode()
    return assets


def compare(release, head, tag, assets, draft):
    require(release['tag_name']==tag and release['target_commitish']==head, 'different release revision')
    require(release['draft'] is draft and not release['prerelease'], 'unexpected release state')
    pending = set(assets)
    for entry in release['assets']:
        name = entry['name']
        require(name in pending, 'duplicate or unexpected asset')
        require(entry['state']=='uploaded' and entry['size']==len(assets[name])
                and entry['digest']=='sha256:'+digest(assets[name]), 'asset mismatch '+name)
        pending.remove(name)
    return sorted(pending)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('tag')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--pending',type=Path,help='list missing assets on an existing draft')
    mode.add_argument('--verify-draft',type=Path,help='check draft metadata from the releases API')
    mode.add_argument('--verify',type=Path,help='check published metadata from the releases API')
    args = parser.parse_args()
    require(re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+',args.tag),'expected a vX.Y.Z tag')
    head = git('rev-parse','HEAD').decode().strip()
    assets = build(head,args.tag)
    doc = args.pending or args.verify_draft or args.verify
    root = Path('work')/('release-'+args.tag)
    if not doc:
        root.mkdir(parents=True, exist_ok=True)
        for name, body in assets.items():
            path = root/name
            require(not path.is_symlink(), 'unexpected destination')
            path.write_bytes(body)
            print(digest(body), path)
    elif args.pending:
        pending = compare(json.loads(doc.read_text()),head,args.tag,assets,True)
        for name in pending:
            path = root/name
            require(path.read_bytes()==assets[name], 'local file changed '+name)
            print(path)
    else:
        require(not compare(json.loads(doc.read_text()),head,args.tag,assets,bool(args.verify_draft)),
                'incomplete release')
        print('PASS ',args.tag,head,'matches all six release files')


if __name__ == '__main__':
    main()
