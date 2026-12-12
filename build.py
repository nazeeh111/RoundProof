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
    section=info.split('sectname __text\n')[1].split('size ')[1]
    n=int(section.split()[0],16)
    need(0<n<=4096)
    lib=ctypes.CDLL(path)
    return ctypes.string_at(getattr(lib,'rp_'+name),n)

def compile_one(src,image,mode,extra=()):
    subprocess.run(['clang','-O3','-ffp-contract='+mode,*extra,'-dynamiclib',src,'-o',image],check=True)

def build(name):
    Path('proofs').mkdir(exist_ok=True)
    src=Path(f'proofs/{name}.c')
    src.write_text(emit(name))
    s=Session()
    try:
        for mode in ('fast','off'):
            base=name+'-'+mode
            image=Path('work',base+'.dylib')
            compile_one(src,image,mode)
            raw=live(image,name)
            proof,reuse=s.prove(raw,name)
            Path('proofs',base+'.bin').write_bytes(raw)
            Path('proofs',base+'.json').write_bytes(canonical(proof))
            print(base,len(raw),proof['graph'],[sum(col) for col in list(zip(*proof['blocks']))[:3]],reuse)
    finally:
        s.close()

if __name__=='__main__':
    build(sys.argv[1])
