"""Check freestanding AArch64 ELF function bodies without loading or linking them."""
from hashlib import sha256
import os
from pathlib import Path
import struct
import subprocess

from check import Session, canonical, decode, need, verify
from generate import emit
from optimize import specialize


def elf_body(data, target):
    """Accept only a single global function covering a relocation-free .text."""
    need(data[:7] == b'\x7fELF\x02\x01\x01' and
         struct.unpack_from('<HH', data, 16) == (1, 183), 'expected AArch64 LE ET_REL')
    shoff, = struct.unpack_from('<Q', data, 40)
    size, count, names_index = struct.unpack_from('<HHH', data, 58)
    need(size == 64 and shoff + count * size <= len(data), 'section table')
    headers = [struct.unpack_from('<IIQQQQIIQQ', data, shoff + size*i) for i in range(count)]

    def section(i):
        h = headers[i]
        need(h[4]+h[5] <= len(data), 'section extent')
        return data[h[4]:h[4]+h[5]]

    def string(strings, offset):
        return strings[offset:strings.index(b'\0', offset)]

    names = section(names_index)
    text, = [i for i, h in enumerate(headers) if string(names, h[0]) == b'.text']
    need(headers[text][1] == 1 and headers[text][2] & 4 and headers[text][3] == 0, 'text section')
    need(not any(h[1] in (4, 9) and h[7] == text for h in headers), 'text relocations')
    raw = section(text)
    table, = [i for i, h in enumerate(headers) if h[1] == 2]
    need(headers[table][9] == 24, 'symbol table')
    strings = section(headers[table][6])
    functions = [(string(strings, n), info, index, value, length)
                 for n, info, _, index, value, length in struct.iter_unpack('<IBBHQQ', section(table))
                 if info & 15 == 2]
    need(functions == [(('rp_' + target).encode(), 0x12, text, 0, len(raw))], 'function extent')
    return raw


def run():
    compiler = os.environ.get('CROSS_CC', 'clang')
    work = Path('work/cross')
    work.mkdir(parents=True, exist_ok=True)
    print(subprocess.check_output([compiler, '--version'], text=True).splitlines()[0])
    s = Session()
    try:
        for target in ('log1pmx', 'expm1mx'):
            for tag in ('sampled', 'tight'):
                root = Path('proofs') if tag == 'sampled' else Path('proofs/tight')
                src = work / f'{target}-{tag}.c'
                src.write_text(emit(target) if tag == 'sampled' else
                               specialize(target, (root / (target + '.grid')).read_bytes()))
                need(src.read_bytes() == (root / (target + '.c')).read_bytes(), 'source drift')
                for mode in ('fast', 'on', 'off'):
                    baseline = root / (target + ('-off' if mode == 'off' else '-fast'))
                    for cpu in ('apple-m1', 'generic'):
                        obj = work / f'{src.stem}-{mode}-{cpu}.o'
                        subprocess.run([compiler, '-target', 'aarch64-linux-gnu', '-ffreestanding',
                                        '-mcpu=' + cpu, '-ffp-contract=' + mode, '-O3', '-c',
                                        src, '-o', obj], check=True)
                        code = elf_body(obj.read_bytes(), target)
                        obj.with_suffix('.bin').write_bytes(code)
                        print(target, tag, mode, cpu, len(code), sha256(code).hexdigest(), end=' ')
                        try:
                            graph = decode(code, target)
                        except (IndexError, KeyError, ValueError, TypeError) as exc:
                            print('REJECT', exc, flush=True)
                            need(cpu == 'generic', 'reference target compiler drift')
                            continue
                        proof, reuse = s.prove(code, target)
                        record = canonical(proof)
                        obj.with_suffix('.json').write_bytes(record)
                        verify(s, target, code, record)
                        same = code == baseline.with_suffix('.bin').read_bytes()
                        if same:
                            need(record == baseline.with_suffix('.json').read_bytes(), 'record drift')
                        print('PASS', graph[1], reuse, 'identical' if same else 'new', flush=True)
    finally:
        s.close()


if __name__ == '__main__':
    run()
