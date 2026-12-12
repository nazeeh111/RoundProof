"""Standalone RP1 verifier. Requires a trusted local build of replay.cpp."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import threading
import time

def need(v, msg='unsupported instruction graph'):
    if not v:
        raise ValueError(msg)

def decode(code, name):
    need(type(code) is bytes and type(name) is str, 'immutable bytes and target required')
    need(name in ('log1pmx','expm1mx'), 'target')
    need(len(code)%4==0 and 100<=len(code)<=192, 'extent')
    words=[v for v, in struct.iter_unpack('<I',code)]
    half=0xbfe0000000000000 if name=='log1pmx' else 0x3fe0000000000000
    # Symbolically execute both straight-line paths. No uninitialized register reads.
    fp,reg={},{}
    x='x'
    square=('*',x,x)
    def ins(w):
        rd,n,m,j=w&31,(w>>5)&31,(w>>16)&31,(w>>10)&31
        imm=(w>>5)&65535
        shift=((w>>21)&3)*16
        if w&0xff800000 in (0xd2800000,0xf2800000):
            need(rd<16)
            prev=reg[rd] if w&0x20000000 else 0
            need(type(prev)==int)
            reg[rd]=(prev&~(65535<<shift))|(imm<<shift)
            return
        need(rd<8)
        if w&~31==0x1e22c000: # fcvt Dd,S0
            need(0 not in fp)
            fp[rd]=x
        elif w&~1023==0x9e670000:
            need(type(reg[n])==int)
            fp[rd]=reg[n]
        elif w&~31 in (0x1e7c1000,0x1e6c1000):
            fp[rd]=0xbfe0000000000000 if w&0x100000 else 0x3fe0000000000000
        elif w&0xffe0fc00==0x1e600800:
            fp[rd]=('*',fp[n],fp[m])
        elif w&0xffe0fc00==0x1e602800:
            fp[rd]=('+',fp[n],fp[m])
        elif w&0xffe08000==0x1f400000:
            fp[rd]=('f',fp[n],fp[m],fp[j])
        else:
            raise ValueError(f'unsupported opcode {w:08x}')

    def other(a,b,p):
        need(a==p or b==p)
        return b if a==p else a

    def product(v,p):
        need(isinstance(v,tuple) and v[0]=='*')
        return other(v[1],v[2],p)

    def stage(v):
        need(isinstance(v,tuple))
        if v[0]=='f':
            return other(v[1],v[2],x),v[3],1
        need(v[0]=='+')
        a,b=v[1:]
        if type(a)==int:
            a,b=b,a
        return product(a,x),b,0

    i=0
    while words[i]&~1023!=0x9e660000:
        ins(words[i])
        i+=1
    transfer,shift,offset,add,cmp_,branch=words[i:i+6]
    src=(transfer>>5)&31
    fast=fp[src]
    reg1=transfer&31
    reg2=shift&31
    reg3=offset&31
    reg4=add&31
    need(max(reg1,reg2,reg3,reg4)<16 and reg2!=reg3)
    need(offset&0xffe00000==0x12800000) # MOVN W
    r=32767-((offset>>5)&65535)
    need(0<=r<=2047)
    # LSR #13 + ADD UXTH, or UBFX #13,#16 + ADD
    need((shift==0x530d7c00+(reg1<<5)+reg2 and
          add==0x0b202000+(reg2<<16)+(reg3<<5)+reg4) or
         (shift==0x530d7000+(reg1<<5)+reg2 and
          add in (0x0b000000+(reg2<<16)+(reg3<<5)+reg4,
                  0x0b000000+(reg3<<16)+(reg2<<5)+reg4)))
    need(cmp_==0x7100001f+(reg4<<5)+(2*r<<10))
    need(branch==0x54000008+((len(words)-2-i-5)<<5),'branch')
    need(words[-2]==0x1e624000+(src<<5) and words[-1]==0xd65f03c0,'exit')
    for t in (reg1,reg2,reg3,reg4):
        reg.pop(t,None)
    a,h,f0=stage(product(fast,square))
    need(h==half)
    for w in words[i+6:-2]:
        ins(w)
    v,h,f3=stage(product(fp[src],square))
    need(h==half)
    v,b,f2=stage(v)
    e,d,f1=stage(v)
    need(all(type(c)==int for c in (a,b,d,e)))
    flags=f0+2*f1+4*f2+8*f3
    need(len(words)==39-flags.bit_count())
    return [int(name=='log1pmx'),flags,r,a,b,d,e]

class Session:
    """One exclusive request at a time. Use a new Session in each worker."""
    def __init__(self, *, stderr=None):
        self._cache={}
        self._lock=threading.Lock()
        self._owner=os.getpid()
        self._broken=False
        self.p=subprocess.Popen([Path(__file__).resolve().parent/'work/replay'],
                                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,text=True)

    def close(self):
        self._enter()
        try:
            self.p.stdin.close()
            self.p.stdout.close()
            need(self.p.wait()==0,'replay failed')
        finally:
            self._lock.release()

    def _enter(self):
        need(os.getpid()==self._owner,'inherited session')
        need(self._lock.acquire(blocking=False),'session busy')

    def prove(self,code,name):
        self._enter()
        try:
            need(not self._broken and self.p.poll() is None,'inactive session')
            return self._prove(code,name)
        finally:
            self._lock.release()

    def _prove(self,code,name):
        graph=decode(code,name)
        key=tuple(graph)
        reuse='graph'
        if key not in self._cache:
            # An interrupted exchange must never pair an old reply with a new graph.
            self._broken=True
            print(*graph,file=self.p.stdin,flush=True)
            result=list(map(int,self.p.stdout.readline().split()))
            need(len(result)==161 and result[0] in (0,1),'numerical obligation')
            reuse='enclosures' if result[0] else 'none'
            self._cache[key]=tuple(tuple(result[j:j+5]) for j in range(1,161,5))
            self._broken=False
        return dict(format='RP1',target=name,abi='A64-LE-RN',lo='38000000',end='38800000',
                    sha256=hashlib.sha256(code).hexdigest(),graph=graph,blocks=[list(row) for row in self._cache[key]]),reuse

def canonical(c):
    return (json.dumps(c,sort_keys=True,separators=(',',':'))+'\n').encode()

def verify(session,name,raw,cert):
    need(type(cert) is bytes,'immutable certificate required')
    proof,reuse=session.prove(raw,name)
    need(canonical(proof)==cert,'certificate mismatch')
    return reuse

if __name__=='__main__':
    if len(sys.argv)<4 or len(sys.argv)%3!=1:
        sys.exit('usage: python3 check.py TARGET FILE.bin FILE.json [TARGET FILE.bin FILE.json ...]')
    session=Session()
    failure=None
    try:
        for i in range(1,len(sys.argv),3):
            name,raw,cert=sys.argv[i:i+3]
            start=time.perf_counter()
            with open(raw,'rb') as f:
                code=f.read(193)
            with open(cert,'rb') as f:
                record=f.read(8193)
            need(len(record)<=8192,'certificate too large')
            reuse=verify(session,name,code,record)
            print('PASS',raw,'reuse',reuse,'seconds',round(time.perf_counter()-start,6))
    except (OSError,ValueError,IndexError,KeyError,TypeError) as exc:
        failure=exc
    finally:
        try:
            session.close()
        except ValueError as exc:
            if failure is None:
                failure=exc
    if failure is not None:
        sys.exit(f'REJECT {failure}')
