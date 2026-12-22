"""Replay the next Gun-Dec state with only the right button held."""
import sys,shutil,struct,zlib
from pathlib import Path
from test_boards1313 import replay,display
from test_boards1315 import OUT as PRIOR
OUT=PRIOR.parent/'nes-window1316'
BASE=PRIOR/'trial05'
NEW=('f230','f280','f350')
OLD=('f240','f295','f370','f260','f480','f372','f339')


def collect(root,key):
    faults={'early':(192,),'edge':(193,256),'mask':(256,)}
    src=OUT/'base' if key in NEW or key in faults else BASE
    if key=='f310':src=OUT/'trial01'
    assert (src/'m4v/rtl/ppu.sv').read_bytes()==(root/'m4v/rtl/ppu.sv').read_bytes()
    dest=root/(key+'-pins.txt')
    if key in faults:
        changes=0
        with dest.open('wb') as dst:
            for line in (src/'f280-pins.txt').read_bytes().splitlines():
                gap,b,y,x,c=line.split()
                if int(y,16)==150 and int(x,16)-1 in faults[key]:
                    assert int(b[-320:-311],2)==int(x,16)-1
                    assert b[-207:-204]==b'000'
                    b=b[:-207]+b'001'+b[-204:]
                    if key=='mask':
                        assert b[-196]==49
                        b=b[:-196]+b'0'+b[-195:]
                    changes+=1
                dst.write(b' '.join((gap,b,y,x,c))+b'\n')
        assert changes==len(faults[key])
    else:
        shutil.copyfile(src/dest.name,dest)
    display(key,OUT=root,GAMES={key:('m4v',0)},edition=1316)


def slot():
    for p in (Path.home()/'Downloads').glob('406d4c9c-80000-1a-*.nsv'):
        b=p.read_bytes()
        if len(b)!=21300 or zlib.crc32(b[36:])!=0xaa12b73c:continue
        assert struct.unpack('<9I',b[:36])==(0x5353454e,1,0x406d4c9c,0x80000,1,21264,5,0xaa12b73c,zlib.crc32(b[:32]))
        return p
    raise FileNotFoundError('stage 2 slot generation 5')


def writes():
    import probe_surom1085 as ref
    from test_boards1312 import rom
    path=OUT/'tests/nes-functional'
    src=(path/'resume.lua').read_text()
    src=src.replace('local shots={}',"""local shots={}
local writes={}
emu.addMemoryCallback(function(a,v)
 if frame<202 then return end
 local s=emu.getState()
 local y,x=s['ppu.scanline'],s['ppu.cycle']
 if y>=8 and y<232 then
  writes[#writes+1]=string.format('%d %d %d %d %d',frame,y,x,v,s['ppu.xScroll'])
 end
end,emu.callbackType.write,0x2005,0x2005)""")
    src=src.replace('if frame>=400 then out:close()',"""if frame>=400 then
 out:write(table.concat(writes,'\\n'))
 out:close()""")
    (path/'scroll.lua').write_text(src)
    ref.ROOT=OUT
    raw=ref.run_script('scroll',rom('dec'),'scroll',OUT,disable_db=True,FRAME=202,HKROM='false',SU='false',BLANK_NMI='true')
    baseline=(OUT/'resume.trace').read_bytes()
    assert raw.startswith(baseline)
    rows=[list(map(int,v.split())) for v in raw[len(baseline):].splitlines()]
    assert rows
    return rows


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        if key=='reference':
            from play_boards1313 import reference
            reference(OUT,jump=slot().read_bytes()[36:],button='right')
        elif key=='writes':
            print(len(writes()))
        elif key.startswith('capture:'):
            collect(root,key.split(':')[1])
        else:
            if root.name=='base' and not (root/'m4v').exists():shutil.copytree(BASE/'m4v',root/'m4v')
            assert (root/'m4v').exists()
            replay(root,key,OUT=OUT,gameplay='f310',edition=1316)
        print(key,flush=True)
