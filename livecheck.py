"""Check the entry bytes of locally built and trusted-to-load Darwin dylibs."""
from pathlib import Path
from build import compile_one,live
from check import Session,verify,need
from generate import emit

s=Session()
try:
    for name in ('log1pmx','expm1mx'):
        src=Path('proofs',name+'.c')
        need(src.read_text()==emit(name),'generated source drift')
        for mode in ('fast','off'):
            base=name+'-'+mode
            image=Path('work',base+'.dylib')
            compile_one(src,image,mode)
            raw=live(image,name)
            reuse=verify(s,name,raw,Path('proofs',base+'.json').read_bytes())
            need(raw==Path('proofs',base+'.bin').read_bytes(),'entry drift')
            print('PASS loaded',base,reuse)
finally:
    s.close()
