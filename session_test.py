"""Exercise public verifier calls, including a deliberately interleaved exchange."""
from pathlib import Path
import hashlib
import json
import threading

from check import Session, canonical, decode, need, verify


def expect(reason, action):
    try:
        action()
    except ValueError as exc:
        need(str(exc) == reason, f'wrong reason: {exc}')
        print('PASS  rejected', reason)
        return
    raise AssertionError('accepted: ' + reason)


def files(target):
    path = Path('proofs', target + '-fast')
    return path.with_suffix('.bin').read_bytes(), path.with_suffix('.json').read_bytes()


def test():
    log, exp = 'log1pmx', 'expm1mx'
    raw, cert = files(log)
    other, record = files(exp)
    wrong = canonical(dict(json.loads(record), blocks=json.loads(cert)['blocks']))
    session = Session()
    try:
        expect('immutable bytes and target required',
               lambda: verify(session, log, bytearray(raw), cert))
        expect('immutable certificate required',
               lambda: verify(session, log, raw, bytearray(cert)))
        # Suspend a real exchange after flush and before receiving its response.
        # A competing request must fail closed, including a cache hit.
        ready, resume = threading.Event(), threading.Event()
        pipe = session.p.stdout
        class PausedReader:
            def readline(self):
                ready.set()
                need(resume.wait(60), 'pause timed out')
                return pipe.readline()
        session.p.stdout = PausedReader()
        outcomes = []
        thread = threading.Thread(target=lambda: outcomes.append(
            verify(session, log, raw, cert)))
        thread.start()
        try:
            need(ready.wait(60), 'worker stalled')
            expect('session busy', lambda: verify(session, exp, other, wrong))
            expect('session busy', session.close)
        finally:
            resume.set()
            thread.join()
            session.p.stdout = pipe
        need(outcomes == ['none'], 'worker mismatch')
        expect('certificate mismatch', lambda: verify(session, exp, other, wrong))
        need(verify(session, exp, other, record) == 'graph')
        need(verify(session, log, raw, cert) == 'graph')
        # A topological reorder keeps the graph, but must bind its own bytes.
        changed = raw[:4] + raw[8:12] + raw[4:8] + raw[12:]
        need(changed != raw and decode(changed, log) == decode(raw, log))
        expect('certificate mismatch', lambda: verify(session, log, changed, cert))
        fresh = canonical(dict(json.loads(cert), sha256=hashlib.sha256(changed).hexdigest()))
        need(verify(session, log, changed, fresh) == 'graph', 'same graph reuse')
        # Real compiler outputs. Explicit builtin FMAs with contraction off
        # have the same semantics as the contracted source but different bytes.
        for target in (log, exp):
            first = Path('proofs/tight', target + '-fast')
            second = Path('fixtures', target + '-explicit')
            code1 = first.with_suffix('.bin').read_bytes()
            code2 = second.with_suffix('.bin').read_bytes()
            cert1 = first.with_suffix('.json').read_bytes()
            cert2 = second.with_suffix('.json').read_bytes()
            need(code1 != code2 and decode(code1, target) == decode(code2, target))
            need(verify(session, target, code1, cert1) == 'enclosures')
            expect('certificate mismatch', lambda: verify(session, target, code2, cert1))
            need(verify(session, target, code2, cert2) == 'graph')
            print('PASS  rebound compiler variant', target, 'all 32 blocks reused')
    finally:
        session.close()
    expect('inactive session', lambda: verify(session, log, raw, cert))
    print('PASS  session exclusivity, response binding and byte-sensitive reuse')


if __name__ == '__main__':
    test()
