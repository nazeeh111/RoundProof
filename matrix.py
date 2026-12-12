import hashlib,subprocess,sys,time,statistics
from pathlib import Path
from build import compile_one,live
from check import Session,verify,canonical,need
from generate import emit

def run(*cmd):
    subprocess.run(cmd,check=True)

def matrix(name):
    src=Path('proofs',name+'.c')
    session=Session()
    for mode in ('fast','off'):
        baseline=Path('proofs',name+'-'+mode+'.bin').read_bytes()
        for tag,extra in [('apple-m1',['-mcpu=apple-m1']),('armv8',['-mcpu=generic']),
                          ('llvm22',[]),('O0',['-O0']),('outlined',[])]:
            image=Path('work',name+'-'+mode+'-'+tag+'.dylib')
            if tag=='llvm22':
                ir=Path('work/rp.ll')
                asm=Path('work/rp.s')
                run('clang','-O3','-ffp-contract='+mode,'-S','-emit-llvm',src,'-o',ir)
                run(sys.executable,'llvm.py',ir,asm)
                run('clang','-dynamiclib',asm,'-o',image)
            elif tag=='outlined':
                hinted=Path('work/hinted.c')
                hinted.write_text(src.read_text().replace('if (bin','if (__builtin_expect(bin').replace('u) {\n        double b','u,0)) {\n        double b'))
                compile_one(hinted,image,mode)
            else:
                compile_one(src,image,mode,extra)
            code=live(image,name)
            print(name,mode,tag,len(code),hashlib.sha256(code).hexdigest(),end=' ')
            try:
                cert,reuse=session.prove(code,name)
            except (KeyError,ValueError,IndexError,TypeError) as e:
                print('REJECT',str(e),flush=True)
                need(tag in ('O0','outlined','armv8','llvm22'),'unexpected rejection')
                continue
            need(tag!='O0')
            print('PASS',reuse,'identical' if code==baseline else 'changed',flush=True)
            if code==baseline:
                verify(session,name,code,Path('proofs',name+'-'+mode+'.json').read_bytes())
            else:
                Path(str(image)+'.bin').write_bytes(code)
                Path(str(image)+'.json').write_bytes(canonical(cert))
        # Compile freestanding exactly the same source for a second OS/ABI.
        obj=Path('work',name+'-'+mode+'.o')
        run('clang','-target','aarch64-linux-gnu','-ffreestanding','-O3','-ffp-contract='+mode,'-c',src,'-o',obj)
        import struct
        elf=obj.read_bytes()
        need(elf[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',elf,18)[0]==183)
        shoff=struct.unpack_from('<Q',elf,40)[0]
        size,count,si=struct.unpack_from('<HHH',elf,58)
        def header(i):
            return struct.unpack_from('<IIQQQQIIQQ',elf,shoff+size*i)
        def section(i):
            h=header(i)
            return elf[h[4]:h[4]+h[5]]
        names=section(si)
        text,=[i for i in range(count) if names[header(i)[0]:].split(b'\0')[0]==b'.text']
        need(not any(header(i)[1] in (4,9) and header(i)[7]==text for i in range(count)))
        raw=section(text)
        print(name,mode,'AArch64 Linux ELF text only',len(raw),hashlib.sha256(raw).hexdigest(),end=' ')
        try:
            cert,reuse=session.prove(raw,name)
            print('PASS',reuse,flush=True)
        except (KeyError,ValueError,IndexError,TypeError) as e:
            print('REJECT',str(e),flush=True)
    session.close()

def timing(name):
    cases=[]
    for mode in ('fast','off'):
        base=Path('proofs',name+'-'+mode)
        cases.append((base.with_suffix('.bin').read_bytes(),base.with_suffix('.json').read_bytes()))
    samples=[[] for _ in range(4)]
    for _ in range(5):
        s=Session()
        for j,k in enumerate((0,1,1)):
            start=time.perf_counter()
            reuse=verify(s,name,*cases[k])
            samples[j].append(time.perf_counter()-start)
            need(reuse==['none','enclosures','graph'][j])
        s.close()
        start=time.perf_counter()
        src=Path('work',name+'-regen.c')
        src.write_text(emit(name))
        image=src.with_suffix('.dylib')
        compile_one(src,image,'off')
        raw=live(image,name)
        s=Session()
        proof,reuse=s.prove(raw,name)
        s.close()
        need(canonical(proof)==cases[1][1])
        samples[3].append(time.perf_counter()-start)
    for tag,vals in zip(['cold-fast','changed-off','same-off','full-off'],samples):
        print(name,tag,round(statistics.median(vals),7),[round(v,7) for v in vals])

if __name__=='__main__':
    for target in ('log1pmx','expm1mx'):
        if sys.argv[1]=='matrix':
            matrix(target)
        else:
            timing(target)
