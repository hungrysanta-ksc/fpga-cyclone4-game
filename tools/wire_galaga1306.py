# SPDX-License-Identifier: MIT
"""Reconstruct both target maps after E1 writes. The SPI peer is transaction based."""
from galaga1306 import previous,link,pictures,ROOT,baseline,Rotating
from wire_galaga1304 import Trial,Machine,palette,blocks,check
from fault_galaga1304 import Fault
import sys,json,copy
from itertools import islice

def layout():
    return Machine(baseline.LINK/'debug/link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout

def change(target,mode,scene,offsets):
    t=Trial(target,mode,offsets)
    t.restart([blocks(p,generation=g) for g,(_,p,_) in enumerate(scene,1)])
    expected=baseline.Run(target,mode)
    expected.model=Rotating()
    pages=[bytearray(4096),bytearray(4096)]
    timeline=[]
    for g,(i,p,ref) in enumerate(scene,1):
        start=len(t.trace)
        assert t.play_frame(g)
        expected.step(g,p,ref)
        m=expected.m
        a=[q for q in t.trace[start:] if q[0]==225 and q[2]==2]
        page=pages[(g-1)%2]
        touched=set()
        for q in a:
            assert q[1] in (2,4,5)
            if q[1]==5:
                assert len(q)==21 and int.from_bytes(q[15:17],'little')>=242
            at=int.from_bytes(q[11:13],'little')
            n=int.from_bytes(q[13:15] if q[1]==2 else q[15:17],'little')
            assert at+n<=4096 and touched.isdisjoint(range(at,at+n))
            touched.update(range(at,at+n))
            data=q[17:-2]
            page[at:at+n]=data if q[1]==2 else data*(n//2)
        if g<=2:assert len(touched)==4096
        assert page==m.u.mem_read(m.video+m.layout['nes_native_video165']['map'],4096)
        timeline.append(dict(frame=i,packets=len(a),wire=sum(map(len,a)),payload=len(touched)))
    return timeline

def expand_suffix(trace):
    # The peer already validates sequence and CRC. Undo only the cold
    # DATA5 -> DATA4 grouping to compare the other fields byte for byte.
    result=[]
    for q in trace:
        if q[0]!=225:
            result.append(q)
            continue
        if q[1:3]==bytes((5,2)):
            at=int.from_bytes(q[11:13],'little')
            length=int.from_bytes(q[15:17],'little')
            assert len(q)==21 and at>=2048 and length>=256 and at+length==4096
            while length:
                n=min(192,length)
                result.append(bytes((225,4,2))+q[5:11]+at.to_bytes(2,'little')+q[13:15]+n.to_bytes(2,'little')+q[17:-2])
                length-=n
                at+=n
        else:
            result.append(q[:3]+q[5:-2])
    return result

def main(trial,*,fold=False):
    offsets=layout()
    scenes=list(islice(pictures(),94,598))
    result={}
    for phase in (0,1):
        subset=scenes[phase:16:2]
        base=change(previous(1305),'debug',subset,offsets)
        src=[blocks(p,generation=g) for g,(_,p,_) in enumerate(scenes[-300+phase::2],1)]
        control=check(previous(1305),'debug',offsets,src)
        for mode in ('debug','release'):
            target=link(trial)
            candidate=change(target,mode,subset,offsets)
            for i in (3,4):
                assert candidate[i]['payload']<base[i]['payload'] and candidate[i]['wire']<base[i]['wire']
            measured=check(target,mode,offsets,src)
            assert measured['ea']==150 and measured['obj']==control['obj']
            assert measured['e8']<=control['e8']
            faults={}
            for key in ('e8_crc','lend_crc','lend_stop'):
                t=Fault(target,mode,offsets)
                t.restart(src)
                for i in (1,2):assert t.play_frame(i)
                cold=t.trace.copy()
                t.cut=key
                for g in range(3,len(src)+1):
                    if not t.play_frame(g):break
                assert t.cut=='rejected' and t.calls.count(234)==g-1
                t.restart(src)
                for i in (1,2):assert t.play_frame(i)
                assert t.trace==cold
                faults[key]=g
            # Re-enter the original 33-column path with nonzero fine X or
            # a changed guard. Both cold pages and the complete stream after undoing any cold suffix fold must match.
            for fine in (True,False):
                data=copy.deepcopy(subset[0][1])
                if fine:data[4][13]|=1<<30
                else:data[0][32]^=1<<14
                streams=[]
                for test in (previous(1305),target):
                    t=Trial(test,mode,offsets)
                    t.restart([blocks(data,generation=i) for i in range(1,4)])
                    for i in (1,2,3):assert t.play_frame(i)
                    streams.append(expand_suffix(t.trace) if fold else t.trace)
                assert streams[0]==streams[1]
            result[mode+str(phase)]=dict(control=base,candidate=candidate,old20=control,new20=measured,
                                         rejected=faults,fallback=True)
    (ROOT/trial/'switch.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':main(sys.argv[1])
