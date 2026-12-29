# SPDX-License-Identifier: MIT
"""JBK slot 1a town, final-BG forced flush into 16-entry E9 endpoint.

Two synthetic left steps move a 21-tag column through the edge of the
captured town after the vertical turn. The trace is a reproduction, not a
reconstruction of the lost E9 payload (SPI clocks RX over TX in place).
Run old-long first to retain the 21-record input, then old-candidate,
candidate and long (or subsequent binary profiles). Supply numbers as
optional arguments to check selected column sizes.
"""
from functools import lru_cache
from hashlib import sha256
from binascii import crc_hqx
from unittest.mock import patch
import json,sys
from village1454_clock import Clock,OUT as OLD,wire,layout
from village1454 import TOWN
from village1454_wrap import fields
from wire_galaga1304 import crc
from town1453_fold import literal
from check_nes_hybrid1275 import R,words

OUT=OLD.parents[1]/'nes-window1455/village'
OUT.mkdir(exist_ok=True,parents=True)
GEN=3591


@lru_cache(None)
def captures():
    with patch.object(wire,'OUT',TOWN):
        first,base=(wire.load(i)[0] for i in (1,2))
    assert first[1]==base[1]
    return first,base


def records(n):
    first,base=captures()
    body,pattern,_=base
    used={v&16383 for v in body[0]}
    fresh=[x for x in range(512,1024) if x not in used and any(pattern[x*16:x*16+16])]
    assert len(fresh)>=n
    def motion(shift):
        a=body[:]
        a[0]=[]
        for y in range(28):
            a[0].extend([fresh[y%n]]*shift+body[0][33*y:33*y+33-shift])
        assert all((v&31)==2 for v in body[4])
        a[4]=[v-shift for v in body[4]]
        return a
    return [first[0],body,body,motion(1),motion(2)]


class Limit:
    """nes_plan_spi200 accepts number 1..16. A rejected packet
    latches host_first[2] and never increments the accepted count."""
    def __init__(self,m):
        self.fault=False
        self.bias=0
        self.m=m
        self.exchange=m.peer.exchange
        m.peer.exchange=self.apply
    def apply(self,tx,t):
        if tx[0]==0xe9:
            assert int.from_bytes(tx[1:3],'little')==len(tx)-8
            assert crc_hqx(tx[4:-4],65535)==int.from_bytes(tx[-4:-2],'big')
            assert crc(tx[:-2],8)==tx[-2] and tx[-1]==165
            if not 1<=tx[3]<=16:
                self.fault=True
                return bytes(len(tx))
        if self.fault:
            assert tx[0]==0xe8
            reply=bytearray(20)
            reply[1:4]=b'\xd7\x04\x80'
            reply[4:6]=self.m.peer.accepted.to_bytes(2,'big')
            reply[14]=4
            reply[19]=crc(reply[1:19],8)
            return bytes(reply)
        data=self.exchange(tx,t)
        if tx[0]!=0xe0 or not self.bias:return data
        out=bytearray(data)
        for at in (3,5):
            n=int.from_bytes(out[at:at+2],'big')
            out[at:at+2]=((n+self.bias)&65535).to_bytes(2,'big')
        out[19]=crc(out[1:19],8)
        return bytes(out)


@lru_cache(None)
def offsets(root,mode):
    return fields(root/mode/'link/src')


def start(root,mode,n):
    m=Clock(root,mode,layout(root,mode))
    m.limit=6000 if mode=='debug' and root.name!='long' else 0
    m.board=0xc8
    m.generations=list(range(GEN-4,GEN+1))
    block=[literal(wire.cpu.video.blocks(d,generation=g),g,255 if i else 0)
           for i,(g,d) in enumerate(zip(m.generations,records(n)))]
    m.restart(block)
    m.limits=Limit(m)
    for i in range(4):assert m.step(i,3*i)
    assert m.peer.sent==m.peer.retired and not m.peer.pending
    assert m.peer.active_gen==3590
    return m


def seed(m,root,mode):
    # Match the last drained credit state in the hardware log. No plan or
    # record was changed. 3588 and 4 complete displays select the same bank.
    f=offsets(root,mode)
    rt=f['nes_native_runtime165']
    win=f['nes_sink_window184']
    m.limits.bias=32747-m.peer.sent
    for name in ('sent','retired'):
        loc=m.runtime+rt['transport']+win[name]
        assert words(m,loc,2)==m.peer.sent
        m.uc.mem_write(loc,(32747).to_bytes(2,'little'))
    for loc in [m.runtime+rt['frames'],m.runtime+rt['sink']+16,R+m.layout['nes_resident211']['serial']]:
        assert words(m,loc,4)==4
        m.uc.mem_write(loc,(3588).to_bytes(4,'little'))
    return rt


def trial(root,mode,n,old):
    m=start(root,mode,n)
    rt=seed(m,root,mode)
    pos=len(m.trace)
    ok=m.step(4,12)
    tx=m.trace[pos:]
    batches=[q for q in tx if q[0]==233]
    assert tx[0][:3]==b'\xe1\x01\x00'
    assert tx[1][0]==233
    result=dict(n=n,advanced=ok,batches=[q[3] for q in batches],lengths=[len(q) for q in batches])
    if old and n>16:
        assert not ok and m.limits.fault and len(batches)==1
        assert len(batches[0])==8+7*n and batches[0][3]==n
        assert m.peer.accepted==0
        failure=m.runtime+rt['result']
        plan=m.runtime+rt['plan']
        sink=m.runtime+rt['sink']
        tr=m.runtime+rt['transport']
        sig=bytes(m.uc.mem_read(failure,3))
        assert sig==bytes([5,0,7]),sig
        assert words(m,sink+31,1)==5 and words(m,plan+27,1)==4
        assert words(m,plan+20,2)==1 and words(m,plan+24,2)==3591
        assert bytes(m.uc.mem_read(tr+20,6))==bytes.fromhex('ec7fec7f0100')
        assert bytes(m.uc.mem_read(tr+34,5))==bytes.fromhex('0001010200')
        assert words(m,m.runtime+rt['frames'],4)==3588
        assert words(m,m.runtime+rt['generation'],2)==3590
        if 'nes_plan215' in m.symbols:
            diag=bytes(m.uc.mem_read(m.symbols['nes_plan215'],30))
            assert diag[7:10]==bytes([1,4,1])
            assert diag[10:]==bytes.fromhex('00d7048000000000000000000000040000000015')
            result['first_reply']=diag[10:].hex()
        result['sig']='rt5/rx0/v7/sink5/plan4/flags02/32748=32748'
        if n==21:
            (OUT/'e9-21.bin').write_bytes(batches[0])
    else:
        assert ok and not m.limits.fault and m.peer.sent==m.peer.retired
        assert m.peer.active_gen==3591
        assert len([q for q in tx if q[0]==225 and q[1:3]==b'\x0a\x02'])==1
        expected=[n] if n<=16 else [15,n-15]
        assert result['batches']==expected+[1],result
        combined=b''.join(q[4:-4] for q in batches[:-1])
        assert len(combined)==7*n and all(combined[i:i+3]==b'\x80\x07\x0e' for i in range(0,len(combined),7))
        if n==21:
            for q in batches[:-1]:
                (OUT/('e9-fixed-%d.bin'%q[3])).write_bytes(q)
            assert combined==(OUT/'e9-21.bin').read_bytes()[4:-4]
        result.update(column=1,final=m.peer.last.hex(),sha=sha256(combined).hexdigest())
    return result


if __name__=='__main__':
    key=sys.argv[1]
    old=key.startswith('old-')
    root=(OLD.parent if old else OUT.parent)/key.removeprefix('old-')
    report={}
    for mode in (('debug',) if root.name=='long' else ('release','debug')):
        rows=report[mode]=[]
        for n in map(int,sys.argv[2:] or (21,15,16,17,28)):
            r=trial(root,mode,n,old)
            rows.append(r)
            print(key,mode,r,flush=True)
    (OUT/(key+'-replay.json')).write_text(json.dumps(report,indent=2)+'\n')
