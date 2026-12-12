"""Generate, link and read back a private single-function dylib on macOS ARM64."""
import ctypes
import subprocess
import sys
from pathlib import Path
from generate import emit
from check import Session, canonical, need

def live(image,name):
    # dlopen only trusted local builds. Use section size as a candidate, never as proof.
    path=str(image.resolve())
    info=subprocess.check_output(['otool','-l',path],text=True)
    sections=info.split('sectname __text\n')
    need(len(sections)==2,'expected a single text section')
    section=sections[1].split('Section\n',1)[0]
    address=int(section.split('addr ')[1].split()[0],16)
    n=int(section.split('size ')[1].split()[0],16)
    need(0<n<=4096)
    symbols=subprocess.check_output(['nm','-gU',path],text=True).splitlines()
    need([row.split() for row in symbols if row.strip()] ==
         [[f'{address:016x}', 'T', '_rp_'+name]],'entry must start at text offset zero')
    lib=ctypes.CDLL(path)
    return ctypes.string_at(getattr(lib,'rp_'+name),n)

def compile_one(src,image,mode,extra=()):
    subprocess.run(['clang','-O3','-ffp-contract='+mode,*extra,'-dynamiclib',src,'-o',image],check=True)

def build(name, out=Path('work/regenerated')):
    out.mkdir(parents=True,exist_ok=True)
    src=out/(name+'.c')
    src.write_text(emit(name))
    s=Session()
    try:
        for mode in ('fast','off'):
            base=name+'-'+mode
            image=Path('work',base+'.dylib')
            compile_one(src,image,mode)
            raw=live(image,name)
            proof,reuse=s.prove(raw,name)
            (out/(base+'.bin')).write_bytes(raw)
            (out/(base+'.json')).write_bytes(canonical(proof))
            print(base,len(raw),proof['graph'],[sum(col) for col in list(zip(*proof['blocks']))[:3]],reuse)
    finally:
        s.close()

if __name__=='__main__':
    build(sys.argv[1])
