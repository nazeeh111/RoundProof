"""Deliberately invalid proofs and byte mutations, including rehashed ones."""
import hashlib,json,subprocess
from pathlib import Path
import struct
from check import Session, canonical, verify, need, decode

def reject(label,fn):
    try:
        fn()
    except (ValueError,KeyError,IndexError,TypeError) as e:
        print('PASS  rejected',label,str(e))
    else:
        raise AssertionError(label)

def tests(name):
    p=Path('proofs',name+'-fast')
    raw=p.with_suffix('.bin').read_bytes()
    cert=p.with_suffix('.json').read_bytes()
    c=json.loads(cert)
    s=Session()
    proof,_=s.prove(raw,name)
    proof['blocks'][0][0]=-1
    reject('mutable-alias',lambda:verify(s,name,raw,canonical(proof)))
    verify(s,name,raw,cert)
    for tag,field,value in [('coverage','blocks',c['blocks'][:-1]),
                            ('mode','abi','A64-LE-RZ'),('identity','sha256','0'*64),
                            ('domain','lo','37ffffff'),('flags','graph',[0]*7)]:
        reject(tag,lambda:verify(s,name,raw,canonical(dict(c,**{field:value}))))
    reject('stale-after-contraction',lambda:verify(s,name,Path('proofs',name+'-off.bin').read_bytes(),cert))
    reject('duplicate-key',lambda:verify(s,name,raw,b'{"abi":"A64-LE-RN",'+cert[1:]))
    words=list(struct.unpack('<35I',raw))
    def edit(changes):
        w=words.copy()
        for i,v in changes.items():
            w[i]=v
        return struct.pack('<35I',*w)
    for label,i,word in [('call',0,0x94000000),('return',34,0xd65f03a0),
                         ('branch',13,words[13]^32),('alias',11,words[11]^32),
                         ('fmsub',6,words[6]^32768),('load',17,0xf9400000),
                         ('bad-source',7,words[7]^(7<<16))]:
        mutated=edit({i:word})
        forged=canonical(dict(c,sha256=hashlib.sha256(mutated).hexdigest()))
        reject(label,lambda:verify(s,name,mutated,forged))
    s.close()
    # Legal graphs with invalid arithmetic. Recompute hash AND graph to get past syntax.
    for tag,changes in [('radius-zero',{10:0x12800000+(32767<<5)+(words[10]&31),
                                        12:words[12]&~(4095<<10)}),
                        ('slow-coefficient',{16:words[16]^(256<<5)})]:
        mutated=edit(changes)
        graph=decode(mutated,name)
        forged=canonical(dict(c,graph=graph,sha256=hashlib.sha256(mutated).hexdigest()))
        t=Session(stderr=subprocess.PIPE)
        reject(tag,lambda:verify(t,name,mutated,forged))
        need(t.p.wait(timeout=5)==1,'expected numerical failure')
        need(t.p.stderr.read().strip()=='failed obligation','wrong failure reason')
        t.p.stdin.close()
        t.p.stderr.close()
for name in ('log1pmx','expm1mx'):
    tests(name)
print("PASS  34 negative tests")
