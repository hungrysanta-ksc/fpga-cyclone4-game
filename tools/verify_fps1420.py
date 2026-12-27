# SPDX-License-Identifier: MIT
from unittest.mock import patch
import verify_fps1417 as v
import telemetry_fps1420 as telemetry
from late_fps1420 import pixels
from stream_fps1417 import decode,run,stats,blocks,frame,old_stream
import check_fps1418 as checks
import handshake_fps1418 as handshake

from replay_fps1420 import OUT,ARM,BASE,RTL,root,scenes
from concurrent.futures import ProcessPoolExecutor
import sys,json

def check(key):
    with patch.multiple(checks,ARM=ARM,OUT=OUT):
        checks.check(key)

if __name__=='__main__' and sys.argv[1:]==['matrix']:
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(check,['debug','release','routes',*checks.prev.GAMES]))


def checkpixels(job):
    mode,start=job
    return dict(pixels(ARM,mode,start),mode=mode)

if __name__=='__main__' and sys.argv[1:]==['pixels']:
    with ProcessPoolExecutor(3) as pool:
        rows=list(pool.map(checkpixels,[(m,i) for m in ('debug','release') for i in (3458,3459)]))
    (OUT/'pixels.json').write_text(json.dumps(rows,indent=2))


def non_tile(tx):
    return sorted((q[1:3],q[11:-2]) for q in tx if q[0]==225 and q[1]!=7)

def fragmented():
    seq=old_stream('closed')[:2]
    for n in (14,15,16,27,28,29,30,31,43,44,45,46,59,60,61,87):
        f=frame(2988).copy()
        order=list(range(0,n,2))+list(range(1,n,2))
        f[0]=[256+order[(j//33*32+j%33)%n] for j in range(924)]
        seq.append(blocks(f,generation=len(seq)+1))
    return seq

def compare(scene):
    frames=fragmented() if scene=='fragmented' else scenes(scene)
    before=list(run(BASE,frames))
    result={}
    for mode in ('debug','release'):
        now=list(run(ARM,frames,mode=mode))
        cached=[False,False]
        for i,((a,_),(b,_)) in enumerate(zip(before,now,strict=True)):
            expected=decode(a)
            actual=decode(b)
            assert expected[0,0]==(b'\x82',())
            if (0,0) not in actual:
                assert i>=2 and actual and cached[i%2]
                del expected[0,0]
            else:
                cached[i%2]=True
            assert actual==expected,(scene,i,len(actual),len(expected))
            assert v.oam(a)==v.oam(b)
            assert non_tile(a)==non_tile(b),(scene,i,'ordinary')
            assert all(1<=q[3]<=16 for q in b if q[0]==233)
        v.visible(scene,now,(2987,3) if scene=='ten' else None)
        if mode=='debug':first=now
        else:assert [a for a,_ in first]==[b for b,_ in now]
    for key,rows in (('gaps',before),('fixed',now)):
        r=[stats(*c) for c in rows[2:]]
        result[key]={f:sum(x[f] for x in r) for f in ('wire','tiles','packets','bulk','map_bytes','e0','e8')}
        result[key]['frames']=len(r)
    print('PASS',scene,result,flush=True)
    return scene,result

def guard():
    from check_nes_hybrid1275 import R
    from stream_fps1417 import Trial,layout
    for m in ('debug','release'):
        for bank in (0,1):
            l=layout(ARM,m)
            machine=Trial(ARM,m,l)
            machine.restart(scenes('ten'))
            machine.uc.mem_write(machine.symbols['nes_board_id'],bytes([164]))
            for g in range(1,3+bank):
                assert machine.play_frame(g)
            addr=R+l['nes_resident211']['resident']+bank*144
            byte=machine.uc.mem_read(addr,1)[0]
            assert byte&1
            machine.uc.mem_write(addr,bytes([byte&254]))
            j=len(machine.trace)
            assert machine.play_frame(3+bank)
            assert (0,0) in decode(machine.trace[j:])
    return True


def aliases():
    """Slot 0 stays zero. Real BG and OBJ data in the same group must be retired."""
    from check_nes_hybrid1275 import R
    from stream_fps1417 import Trial,layout
    import struct
    checked=[]
    for m in ('debug','release'):
        l=layout(ARM,m)
        t=Trial(ARM,m,l)
        meta=l['nes_resident211']
        for board in (0x84,0x88,0x9f,0xa0,0xa4,0xbd):
            for changed in (255,256+63):
                t.restart([])
                t.uc.mem_write(t.symbols['nes_board_id'],bytes([board]))
                def begin(epoch,g,ch):
                    assert t.call('nes_resident211_begin',[R,epoch,1+ch,g,1,1])
                begin(1,1,0)
                # The special BG slot zero has no CHR backing. Adjacent slots
                # use 4 KiB pages 0..3, including two aliases of group 63.
                tags=[255,511,767,1023]
                for field,fmt,values in [('bg','5H',[65534]+tags),('obj','4I',[tag|0xff0000 for tag in tags]),
                                         ('bg_slots','H',[5]),('obj_slots','H',[4])]:
                    t.uc.mem_write(R+meta[field],struct.pack('<'+fmt,*values))
                for g,bank in ((1,0),(2,1)):
                    if g==2:begin(1,2,0)
                    for offset,bits in ((0,31),(128,15)):
                        t.uc.mem_write(R+meta['dirty']+offset,bytes([bits]))
                    t.uc.mem_write(R+meta['prepared'],bytes([1]))
                    assert t.call('nes_resident211_commit',[R,g,g,bank,1])
                begin(1,3,changed)
                eligible={0x88:4,0x9f:1,0xa0:1,0xbd:3}.get(board,15)
                expect=15^(eligible & (15 if changed==255 else 10))
                for bank in (0,1):
                    base=R+meta['resident']+144*bank
                    bg=t.uc.mem_read(base,1)[0]
                    obj=t.uc.mem_read(base+128,1)[0]
                    assert (bg,obj)==(1+2*expect,expect),(board,changed,bg,obj,expect)
                t.uc.mem_write(R+meta['prepared'],bytes([1]))
                assert t.call('nes_resident211_commit',[R,3,3,0,1])
                begin(2,4,0)
                assert not any(t.uc.mem_read(R+meta['resident'],288))
                checked.append([m,board,changed])
    return checked

def verify():
    result={}
    with patch.object(v,'profile',root),patch.object(v.prev,'RTL',RTL):
        for test in ('pins','pixels','guards','resume','receipts'):
            k,r=v.other((test,ARM.name))
            print('PASS',k,flush=True)
            result[k]=r
    result['invalid_bank']=guard()
    result['aliases']=aliases()
    a,b=[handshake.check(ARM,m) for m in ('debug','release')]
    assert a==b
    result['handshake']=a
    result['probes']=telemetry.test(ARM)
    with ProcessPoolExecutor(3) as pool:
        result['streams']=dict(pool.map(compare,('closed','walk','late','ten','even','odd','entry','wipe','eight','fragmented')))
    (OUT/'evidence.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__' and not sys.argv[1:]:
    verify()
