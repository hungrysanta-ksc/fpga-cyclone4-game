# SPDX-License-Identifier: MIT
"""Retain actual E1 order and feed it into the packed 65816 using the 1435 bus."""
import json
from hashlib import sha256
from struct import unpack_from
from concurrent.futures import ProcessPoolExecutor
from prepare_fps1437 import OUT, ARM, BASE, MODES
from scroll_fps1433 import fixture, Trial, layout, UC_HOOK_CODE, packet_rows
from wire_nes_hybrid1275 import REGS
from replay_fps1432 import play, video


class Meter(Trial):
    def start(self):
        self.txs=[]
        return super().start()

    def transfer(self,uc,addr,size,userdata):
        _,ptr,_,n=(uc.reg_read(reg) for reg in REGS)
        op=uc.mem_read(ptr,1)[0]
        self.txs.append((op,n))
        super().transfer(uc,addr,size,userdata)


def trial(job):
    name,mode=job
    root=BASE if name=='base' else OUT/name
    m=Meter(root,mode,layout(root,mode))
    marks={}
    def mark(uc,addr,size,arg):
        marks[m.peer.generation]=len(m.trace)
    addr=m.symbols['nes_sink212_seal']&~1
    m.uc.hook_add(UC_HOOK_CODE,mark,begin=addr,end=addr)
    scenes=fixture()
    results={}
    for key,frames in [('left',scenes['left']),('turn',scenes['turn'][18:])]:
        marks.clear()
        stats=play(m,0x84,frames)
        trace=m.trace
        cut=[i for i,q in enumerate(trace) if q[:2]==bytes((225,1))]+[len(trace)]
        assert len(cut)==len(frames)+1 and m.peer.retired==m.peer.sent
        calls=iter(m.txs)
        lines=[]
        sample=[]
        banks=[({},bytearray(4096)) for _ in range(2)]
        oam,cgram=bytearray([255])*544,bytearray([255])*512
        for g,(lo,hi) in enumerate(zip(cut,cut[1:]),1):
            tx=trace[lo:hi]
            bank=banks[(g-1)&1]
            video.upload(tx,bank,oam,cgram,frames[g-1][1])
            wire=0
            e8=0
            ticks=[]
            for q in tx:
                while True:
                    op,n=next(calls)
                    if op in (225,233,234,235):
                        assert op==q[0] and n==len(q)
                        break
                    if ticks:
                        wire+=n
                        e8+=int(op==232)
                ticks.append(wire)
                wire+=n
                if q[0]!=225:
                    continue
                data=q[1:-2]
                bulk=b''
                if data[0]==7:
                    kind=data[1]
                    off,_,length=unpack_from('<HHH',data,10)
                    size=16<<kind
                    for slot in range(off//size,(off+length)//size):
                        pl=bank[0][kind,slot]
                        bulk+=bytes(pl[i] for j in range(8) for i in (j,j+8))+bytes(16*kind)
                    assert len(bulk)==length
                lines.append(f'{data.hex()} {bulk.hex()} {wire}\n')
            maps=packet_rows(tx)
            direct=any(q[:3]==bytes((225,10,2)) for q in tx)
            if g>2 and stats['trace'][g-1][4]==28 and not (key=='turn' and g in (7,8)):
                idx=next(i for i,q in enumerate(tx) if q[0]==233)
                bulk=next(i for i,q in enumerate(tx) if q[:2]==bytes((225,7)))
                sample.append(dict(g=g,direct=direct,rows_before_request=len(packet_rows(tx[:idx])),
                                   rows_before_bulk=len(packet_rows(tx[:bulk])),
                                   rows_before_seal_function=len(packet_rows(trace[lo:marks[g]])),
                                   e9=sum(q[0]==233 for q in tx),e8=e8,
                                   request_at_B=ticks[idx],bulk_at_B=ticks[bulk],
                                   total_B=wire))
        if mode=='debug':
            (OUT/f'{key}-{name}.txt').write_bytes(''.join(lines).encode())
        results[key]=dict(pixels=stats['pixels_sha256'],trace=sha256(''.join(lines).encode()).hexdigest(),
                          samples=sample)
    return results


def schedules():
    jobs=[(name,m) for name in ('base','tail','overlap','prime','flow',ARM.name) for m in MODES]
    with ProcessPoolExecutor(4) as pool:
        result=dict(zip(jobs,pool.map(trial,jobs),strict=True))
    check(result)


def check(result):
    for (name,m),scenes in result.items():
        for key,run in scenes.items():
            assert run==result[name,'debug'][key]
            ref=result['base',m][key]
            assert run['pixels']==ref['pixels']
            if name==ARM.name:
                assert len(run['samples'])==len(ref['samples'])>0
                for now,old in zip(run['samples'],ref['samples']):
                    assert now['g']==old['g']
                    if now['direct']:
                        assert now['e9']==2 and now['request_at_B']<old['request_at_B'] and now['total_B']<old['total_B']
                        continue
                    assert now['e9']==old['e9']==1
                    assert now['request_at_B']<old['request_at_B']
                    assert now['bulk_at_B']<old['bulk_at_B']
                    assert now['rows_before_seal_function']>old['rows_before_seal_function']
    (OUT/'schedules-final.json').write_bytes(json.dumps({n:r for (n,m),r in result.items() if m=='debug'},indent=2).encode())


if __name__=='__main__':
    schedules()
