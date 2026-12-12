"""Render only the RP1 instructions in the eight bundled kernels.

These labels are for readers. Acceptance still comes from check.decode.
The optional cross-check assembles each listing and compares every byte.
"""
from pathlib import Path
import os
import struct
import subprocess
import sys


def instruction(w):
    rd, n, m, a = w & 31, (w >> 5) & 31, (w >> 16) & 31, (w >> 10) & 31
    imm, shift = (w >> 5) & 65535, (w >> 21 & 3) * 16
    if w & 0xff800000 in (0xd2800000, 0xf2800000):
        op = 'movk' if w & 0x20000000 else 'movz'
        return f'{op} x{rd}, #0x{imm:x}' + (f', lsl #{shift}' if shift else '')
    if w & ~31 == 0x1e22c000:
        return f'fcvt d{rd}, s0'
    if w & ~1023 == 0x9e670000:
        return f'fmov d{rd}, x{n}'
    if w & ~31 in (0x1e7c1000, 0x1e6c1000):
        return f'fmov d{rd}, #' + ('-0.5' if w & 0x100000 else '0.5')
    if w & 0xffe0fc00 == 0x1e600800:
        return f'fmul d{rd}, d{n}, d{m}'
    if w & 0xffe0fc00 == 0x1e602800:
        return f'fadd d{rd}, d{n}, d{m}'
    if w & 0xffe08000 == 0x1f400000:
        return f'fmadd d{rd}, d{n}, d{m}, d{a}'
    if w & ~1023 == 0x9e660000:
        return f'fmov x{rd}, d{n}'
    if w & ~1023 == 0x530d7c00:
        return f'lsr w{rd}, w{n}, #13'
    if w & ~1023 == 0x530d7000:
        return f'ubfx w{rd}, w{n}, #13, #16'
    if w & 0xffe00000 == 0x12800000:
        return f'movn w{rd}, #0x{imm:x}'
    if w & 0xffe0fc00 in (0x0b202000, 0x0b000000):
        return f'add w{rd}, w{n}, w{m}' + (', uxth' if w & 0x200000 else '')
    if w & 0xffc0001f == 0x7100001f:
        return f'cmp w{n}, #{w >> 10 & 4095}'
    if w & 0xff00001f == 0x54000008:
        return 'b.hi .Lresult'
    if w & ~0x3e0 == 0x1e624000:
        return f'fcvt s0, d{n}'
    if w == 0xd65f03c0:
        return 'ret'
    raise ValueError(f'unknown listing word {w:08x}')


def listing(raw):
    words = [v for v, in struct.iter_unpack('<I', raw)]
    guard, = [i for i, w in enumerate(words) if w & ~1023 == 0x9e660000]
    lines = [instruction(w) for w in words]
    if lines[guard+5] != 'b.hi .Lresult' or lines[-1] != 'ret':
        raise ValueError('unsupported branch layout')
    return {'guard': guard, 'asm': lines}


def source(kernel):
    name = 'rp_' + kernel['target']
    lines = list(kernel['asm'])
    lines.insert(-2, '.Lresult:')
    return '\n'.join(['.text', f'.globl {name}', f'.type {name},%function', name+':',
                      *lines, f'.size {name}, .-{name}', ''])


def compare():
    import json
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root))
    from cross import elf_body

    compiler = os.environ.get('CROSS_CC', 'clang')
    dest = root/'work/listings'
    dest.mkdir(parents=True, exist_ok=True)
    html = (root/'docs/index.html').read_text()
    data = json.loads(html.split('<script type="application/json" id="records">')[1].split('</script>')[0])
    if len(data['kernels']) != 8:
        raise ValueError('expected eight bundled listings')
    for key, kernel in data['kernels'].items():
        raw = (root/(kernel['base']+'.bin')).read_bytes()
        if kernel['body'] != raw.hex() or kernel['asm'] != listing(raw)['asm']:
            raise ValueError('stale listing '+key)
        src = dest/(key.replace('/', '-')+'.s')
        obj = src.with_suffix('.o')
        src.write_text(source(kernel))
        subprocess.run([compiler, '-target', 'aarch64-linux-gnu', '-c', src, '-o', obj], check=True)
        if elf_body(obj.read_bytes(), kernel['target']) != raw:
            raise ValueError('reassembly mismatch '+key)
        print('PASS ', key, len(raw), 'reassembled entry bytes')


if __name__ == '__main__':
    compare()
