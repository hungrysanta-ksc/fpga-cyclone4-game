from compare_cart120 import index,render
from play_cart1150 import *
SAMPLES={'tiny2':[7,11,38,21]}
SAVE={k:v[-1] for k,v in SAMPLES.items()}

def regression():
    """Send the two preceding editions' captured inputs to both new ARM links."""
    import verify_cart1149 as a,verify_cart1148 as b
    matches=[]
    for edition,m in [(1149,a),(1148,b)]:
        for game,seconds in m.SAMPLES.items():
            board=m.GAMES[game]
            data=m.rom(game).read_bytes()[16+(1<<m.CARTS[board[0]][1]):]
            for sec in seconds:
                key=game+str(sec)
                result=render(m.OUT,key,edition,OUT,m.CARTS,board,data)
                assert result['status']=='match',(key,result)
                matches.append(key)
    return matches

def wiring():
    """Replay the observed writes with both address selections at the same NMI."""
    import struct
    events=list(struct.iter_unpack('<HHB',(OUT/'tiny2.ports').read_bytes()))
    assert not any(a in (0x9010,0x9030,0x9008,0x9028) for _,a,v in events)
    assert not any(a<0x8000 for _,a,v in events)
    frames=[]
    controls=set()
    errors={}
    for bit in (3,4):
        mismatches=[0,0,0]
        pos=0
        banks=[0,0,0,31]
        chr_pages=[0]*8
        ctrl=0
        for record in (OUT/'tiny2.states').read_text().split('FRAME ')[1:]:
            lines=record.splitlines()
            frame=int(lines[0])
            if bit==3:frames.append(frame)
            m=dict(l.split('=',1) for l in lines[1:])
            while pos<len(events) and events[pos][0]<frame:
                _,a,v=events[pos]
                pos+=1
                page=a>>12
                odd=(a>>bit)&1
                if page==8:banks[odd]=v&31
                elif page==9 and not odd:banks[2]=v&31
                elif 10<=page<=13:chr_pages[2*(page-10)+odd]=v
                elif page==14 and not odd:ctrl=v
            mismatches[0]+=int(banks!=[int(m[f'mapper.page{i}']) for i in range(4)])
            mismatches[1]+=int(chr_pages!=[int(m[f'mapper.chrMemoryOffset{4*i}'])//1024 for i in range(8)])
            mismatches[2]+=int(ctrl!=int(m['mapper.controlFlags']))
            if bit==3:controls.add(ctrl)
        errors['A'+str(bit)]=mismatches
    assert frames==[60*i+j for i in range(1,121) for j in (0,1) if 60*i+j!=5100]
    assert errors['A3']==[0,0,0] and errors['A4'][1]>0,errors
    return dict(nmi_samples=len(frames),missing=[5100],writes=len(events),control=sorted(controls),
                prg_chr_control_mismatches=errors,fm_writes=0,legacy_matches=regression())

def picture(key,*,blank_chr=False):
    game=next(g for g in GAMES if key.startswith(g))
    pattern=rom(game).read_bytes()[16+(1<<CARTS[GAMES[game][0]][1]):]
    if blank_chr:pattern=bytes(len(pattern))
    return render(OUT,key,1150,OUT,CARTS,GAMES[game],pattern)
if __name__=='__main__':
    for key in sys.argv[1:]:
        print(key,str(picture(key))[:620],flush=True)
