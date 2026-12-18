"""Gun-Dec 2-1. Import the CRC-matched pair and walk right with B."""
import sys,shutil,struct,zlib
from pathlib import Path
from test_boards1313 import replay,display
from test_boards1314 import OUT as PRIOR
OUT=PRIOR.parent/'nes-window1315'
BASE=PRIOR/'trial02'


def slots():
    files={}
    for f in (Path.home()/'Downloads').glob('406d4c9c-80000-1?-*.nsv'):
        blob=f.read_bytes()
        head=struct.unpack('<9I',blob[:36])
        if head[6] not in (3,4):continue
        assert head==(0x5353454e,1,0x406d4c9c,0x80000,1,21264,head[6],0xaa26cc33,zlib.crc32(blob[:32]))
        assert len(blob)==21300 and zlib.crc32(blob[36:])==head[7]
        files[head[6]]=f
    assert files[3].read_bytes()[36:]==files[4].read_bytes()[36:]
    return files


def source(key):
    if key=='f372':return OUT.parent/'nes-window1313'
    if key in ('f480','f530','f830'):return PRIOR
    if key=='f260':return OUT.parent/'nes-window1315-inputB'
    if key=='f339':return OUT.parent/'nes-window1315-takeoff'
    return OUT


def monitor(root):
    # Every selected read drives, writes receive, and a collision
    # tri-states the bus. Verify the new status tap for both owners.
    top=(root/'m4v/fxpak_nes_screen137_top.sv').read_text()
    assert '.bus_drive(!SNES_READ_IN&&!consumer_oe)' in top
    for i in range(64):
        reset,read,write,rom,sink,tag=[i>>j&1 for j in range(6)]
        rd=read and not write
        wr=write and not read
        so=not(sink and (wr or (rd and tag)))
        bo=not(rom and (rd or wr))
        oe=reset or so==bo
        direction=not oe and (rom and rd if so else sink and rd)
        assert (direction and not oe)==(read and not oe)
    return 64


def collect(root,key):
    sim=OUT/'trial01'
    assert (root/'m4v/rtl/ppu.sv').read_bytes()==(sim/'m4v/rtl/ppu.sv').read_bytes()
    path=sim/(('f260' if key=='left' else key)+'-pins.txt')
    dest=root/(key+'-pins.txt')
    if key=='left':
        edits=0
        with dest.open('wb') as dst:
            for line in path.read_bytes().splitlines():
                gap,b,r,x,color=line.split()
                if int(r,16)==192 and b[-300:-297] in (b'101',b'011') and int(b[-283:-275],2)==119:
                    b=b[:-283]+b'00000000'+b[-275:]
                    edits+=1
                dst.write(b' '.join((gap,b,r,x,color))+b'\n')
        assert edits==2
    else:
        shutil.copyfile(path,dest)
    display(key,OUT=root,GAMES={key:('m4v',0)},edition=1315)


def stable(key):
    # Old gameplay controls from 1312 have fixed fine X through dot 257.
    # Encode those inputs in the new monitor format (no mismatch).
    with (BASE/(key+'-pins.txt')).open('rb') as src:
        for line in src:
            gap,b,r,x,color=line.split()
            if 8<=int(r,16)<232:
                if int(x,16)==1:offset=b[-207:-204]
                if 2<=int(x,16)<=257:
                    assert offset==b[-207:-204]
                    if int(x,16)<257:b=b[:-207]+b'000'+b[-204:]
            yield b' '.join((gap,b,r,x,color))+b'\n'


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        if key in ('reference','referenceB','takeoff'):
            from play_boards1313 import reference
            reference(source({'referenceB':'f260','takeoff':'f339'}.get(key,'f240')),
                      jump=slots()[4].read_bytes()[36:],button='b' if key=='referenceB' else 'a',
                      takeoff=229 if key=='takeoff' else 220)
        elif key in ('sprite','clip'):
            from test_boards1314 import guard
            guard(root,key,source=root,edition=1315)
        elif key.startswith('capture:'):
            collect(root,key.split(':')[1])
        elif key in ('gun','dec','wood'):
            with (root/(key+'-pins.txt')).open('wb') as dst:
                dst.writelines(stable(key))
            display(key,OUT=root,GAMES={key:('m4v',0)},edition=1315)
        else:
            if root.name=='base' and not (root/'m4v').exists():shutil.copytree(BASE/'m4v',root/'m4v')
            assert (root/'m4v').exists()
            replay(root,key,OUT=source(key),gameplay='f295' if root.name=='base' else None,edition=1315)
        print(key,flush=True)
