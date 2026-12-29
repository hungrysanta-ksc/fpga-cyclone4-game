# SPDX-License-Identifier: MIT
"""Replay the actual pre-OBJ buffer, with controlled E0 and E8 replies.
The failed E8 itself was not stored on 1446. Never replay saved pointers."""
from pathlib import Path
import json,struct
from binascii import crc_hqx
from prepare_cart1447 import ARM,BASE,OUT,MODES
from replay_cart1446 import cpu,frame
from check_nes_hybrid1275 import R,W,crc
from unittest.mock import patch

def checkpoint():
    r=(Path.home()/'Downloads/nes-frame-debug1446.bin').read_bytes()[1568:2988]
    assert struct.unpack_from('<HHHBB',r,1088)==(2,110,444,15,4)
    assert r[1098:1102]==bytes([2,1,0,70])
    assert struct.unpack_from('<HH',r,48)==(5447,5446) and r[52:54]==b'\x0a\x02'
    b=r[1132:1250]
    assert b[:4]==bytes([233,110,0,15]) and b[-1]==165
    assert crc(b[:-2],8)==b[-2] and crc_hqx(b[4:-4],65535)==int.from_bytes(b[-4:-2],'big')
    assert all(b[i]==128 for i in range(4,74,7)) and all(b[i]==129 for i in range(74,114,8))
    return r

def case(m,r,fault='',old=False):
    m.restart([])
    u=m.uc
    a=m.runtime
    u.mem_write(m.symbols['nes_board_id'],b'\xc6')
    u.mem_write(m.symbols['nes_plan215'],bytes(30))
    u.mem_write(a+48,r[48:68])
    u.mem_write(a+84,r[84:1068])
    u.mem_write(a+1088,struct.pack('<HHHBB',2,70,444,10,0)+r[1096:1108])
    u.mem_write(a+1112,r[1112:1128])
    u.mem_write(a+1136,r[1136:1206])
    calls=[]
    payload=[]
    def exchange(tx,t):
        op=tx[0]
        calls.append(op)
        if op==0xe9:
            assert tx[-1]==165 and tx[-2]==crc(tx[:-2],8)
            assert crc_hqx(tx[4:-4],65535)==int.from_bytes(tx[-4:-2],'big')
            payload.append(tx[4:-4])
            return bytes(len(tx))
        rep=bytearray(20)
        if op==0xe0:
            rep[1:7]=struct.pack('>BBHH',247,2,5447,5447)
            rep[7:19]=bytes([0,r[52]])+r[54:62]+bytes([101,154])
            if fault=='wrong-map':rep[15]^=1
        else:
            assert op==232,op
            rep[1:6]=bytes([215,4,1,0,2])
            if calls.count(232)==1 or fault=='persistent':
                if fault=='header':rep[1]^=8
                if fault=='count':rep[5]+=1
                if fault=='reserved':rep[18]=5
                if fault in ('fault','fault-crc'):rep[3]=128
                if fault=='descriptor':rep[6]=2
                if fault=='stop':u.mem_write(W-8,b'\0')
        rep[19]=crc(rep[1:19],8)
        if op==232 and (fault=='persistent' or (calls.count(232)==1 and fault in ('crc','stop','fault-crc'))):
            rep[19]^=2
        return bytes(rep)
    m.peer.exchange=exchange
    for i in range(1206,1246,8):
        q=r[i+1:i+7]+bytes([1,r[i+7]])+bytes(k//2 for k in range(16))+bytes(18)
        u.mem_write(0x20031000,q)
        ok=m.call('resident_plan213',[a,0,0x20031000])
        if not ok:break
    success=not fault or (not old and fault in ('crc','header'))
    assert bool(ok)==success,(calls,ok,fault,bytes(u.mem_read(a+1088,22)).hex())
    if success:
        assert payload==[r[1136:1246] if old else r[1136:1206]]
        if not old:
            assert bytes(u.mem_read(a+1136,40))==r[1206:1246]
    else:
        assert not payload
        why={'crc':3,'persistent':3,'fault':4,'fault-crc':3,'count':5,'reserved':2,'descriptor':6}.get(fault)
        if why is not None:
            rec=bytes(u.mem_read(m.symbols['nes_plan215'],30))
            assert rec[7:10]==bytes([1,why,1]) and rec[11:13]==bytes([215,4]),rec
    if old:assert calls[0]==232
    else:
        assert calls[0]==224
        assert calls.count(232)==(0 if fault=='wrong-map' else 2 if fault in ('persistent','crc','header') else 1),calls
    return dict(ops=bytes(calls).hex(' '),accepted=bool(ok))

def main():
    r=checkpoint()
    out={}
    states=[frame(n) for n in ('jbra','jbrwalk')]
    for arm in (BASE,ARM):
        for mode in MODES:
            k=('1446' if arm==BASE else '1447')+'-'+mode
            m=cpu.Trial(arm,mode,cpu.layout(arm,mode))
            old=arm==BASE
            cases=['','crc'] if old else ['','crc','header','persistent','fault','fault-crc','count','descriptor','reserved','stop','wrong-map']
            checks={f or 'clean':case(m,r,f,old) for f in cases}
            print(k,checks,flush=True)
            encode=cpu.video.blocks
            with patch.object(cpu.video,'blocks',lambda p,generation:encode(p,generation=generation,wide=True)):
                seq=cpu.play(m,198,[states[0]]*2+[states[1]]*2+[states[0]]*2,mark_unchanged=False)
            out[k]=dict(checks=checks,sha=seq['pixels_sha256'],frames=seq['frames'])
    assert len(set(t['sha'] for t in out.values()))==1
    (OUT/'jbr-guards.json').write_text(json.dumps(out,indent=2)+'\n')
    print('PASS JBR guard and display')
if __name__=='__main__':main()
