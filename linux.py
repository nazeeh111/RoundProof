"""Native AArch64 Linux tests for reviewed sources and published listings only."""
import hashlib
from pathlib import Path
import platform
import subprocess
import sys

from check import Session, canonical, decode, need, verify
from cross import elf_body

WORK = Path('work/linux')
LISTINGS = Path('work/listings')
N = 1 << 23


def run(*args):
    return subprocess.check_output(args, text=True)


def execute(session, target, source, tag, mode, obj, archived=None):
    """Link and invoke only after obtaining the exact accepted code and record."""
    base = WORK / f'{target}-{source}-{tag}-{mode}'
    try:
        body = elf_body(obj.read_bytes(), target)
        graph = decode(body, target)
    except (IndexError, KeyError, ValueError, TypeError) as exc:
        if archived:
            raise
        print('REJECT', base.name, type(exc).__name__, str(exc), flush=True)
        return 0

    if archived:
        need(body == archived.with_suffix('.bin').read_bytes(), 'reassembled bytes changed')
        record = archived.with_suffix('.json').read_bytes()
    else:
        proof, _ = session.prove(body, target)
        record = canonical(proof)
    verify(session, target, body, record)
    image, raw = base.with_suffix('.so'), base.with_suffix('.bin')
    raw.write_bytes(body)
    base.with_suffix('.json').write_bytes(record)
    subprocess.run(['clang', '-nostdlib', '-shared', '-Wl,-z,defs,-z,noexecstack',
                    obj, '-o', image], check=True)
    symbols = run('readelf', '--dyn-syms', '--wide', image).splitlines()
    symbol, = [line.split() for line in symbols if line.endswith(' rp_'+target)]
    need(symbol[3:5] == ['FUNC', 'GLOBAL'] and int(symbol[2]) == len(body), 'linked symbol extent')
    # The test harness reads the entry bytes and FPCR before its first call.
    matched = run(WORK/'test-loaded', target, image, raw)
    need(matched == f'{N}\n', 'incomplete native comparison')
    print('PASS', base.name, len(body), hashlib.sha256(body).hexdigest(), 'mask', graph[1],
          'matched', N, flush=True)
    return N


def main():
    need((platform.system(), platform.machine(), sys.byteorder) == ('Linux','aarch64','little'),
         'requires little-endian AArch64 Linux')
    WORK.mkdir(exist_ok=True, parents=True)
    print('Linux', platform.release(), platform.machine())
    for cc in ['clang','g++']:
        print(run(cc, '--version').splitlines()[0])
    subprocess.run(['shasum', '-c', 'results/oracles.sha256'], check=True)
    subprocess.run(['clang','-O3','-fno-fast-math','test-loaded.c','-ldl','-o',WORK/'test-loaded'],
                   check=True)
    original = compiled = builds = 0
    session = Session()
    try:
        for target in ('log1pmx','expm1mx'):
            for style in ('sampled','tight'):
                root = Path('proofs/tight' if style == 'tight' else 'proofs')
                for mode in ('fast','off'):
                    obj = LISTINGS / f'{target}-{style}-{mode}.o'
                    original += execute(session, target, 'listing', style, mode, obj,
                                        root / f'{target}-{mode}')
            src = Path('proofs/tight') / (target+'.c')
            # GCC provides __builtin_bit_cast in C++20. The wrapper only supplies C linkage.
            cxx = WORK / (target+'.cpp')
            cxx.write_text('extern "C" {\n'+src.read_text()+'}\n')
            for cc, tag, flags in [('clang','apple-m1',['-mcpu=apple-m1']),
                                   ('clang','generic',['-mcpu=generic']),
                                   ('g++','generic',['-std=gnu++20','-mcpu=generic'])]:
                for mode in (['fast','on','off'] if cc=='clang' else ['fast','off']):
                    obj = WORK / f'{target}-{cc}-{tag}-{mode}.o'
                    subprocess.run([cc, '-O3', '-ffreestanding', '-fPIC', '-ffp-contract='+mode,
                                    *flags, '-c', cxx if cc == 'g++' else src, '-o', obj], check=True)
                    compiled += execute(session, target, cc, tag, mode, obj)
                    builds += 1
    finally:
        session.close()
    need(original == 8*N and builds == 16, 'missing cases')
    print('PASS archived', original, 'native returns, fresh builds', builds,
          'accepted', compiled//N, 'rejected', builds-compiled//N,
          'additional native returns', compiled)


if __name__ == '__main__':
    main()
