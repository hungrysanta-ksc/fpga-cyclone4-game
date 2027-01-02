# SPDX-License-Identifier: MIT
"""Replay local battle poses on m5u and cool. Use the FLOAT wrapper for rtl."""
from battle1466 import *
import shutil
from unittest.mock import patch
FRAMES={'old':[671,675,679,683], 'attack':[532,549,553,557,561], 'end':[144,204,416,462,560]}
def snapshots(key):
    game,state,tmp,d,src=source(key)
    frames=FRAMES[key]
    base=Path('tests/nes-functional/play1102.lua').read_text()
    tail=base[base.index('local function dump(kind,n)'):]
    tail=tail.replace('frame<@FRAME@','not wanted[frame]').replace('local function snap','local wanted={'+','.join('[%d]=true'%i for i in frames)+'}\nlocal function snap')
    tail=tail.replace('out:write(table.concat({frame','wanted[frame]=false;out:write("POSE1466");out:write(table.concat({frame')
    tail=tail.replace('frame=frame+1','if not restored then return end;frame=frame+1')
    tail=tail.replace('if frame==@FRAME@ then','if frame==1 then').replace('if frame>@FRAME@+400 then out:close();emu.stop(1) end','if frame>@FRAME@+1 then out:close();emu.stop(0) end')
    extra='for i=0,1023 do out:write(string.char(exram[i] or 0)) end;out:write("HISTORY",table.concat(history));' if key=='old' else ''
    tail=tail.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',extra+'out:write(png)')
    tail=tail.replace('if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end','local p=emu.takeScreenshot();out:write("PIC1466",frame," ",p)')
    (d/'poses.lua').write_text(src+tail)
    raw=ref.run_script('poses',game,'poses',tmp,disable_db=True,HEX=state.hex(),FRAME=max(frames),SU='false',HKROM='false',BLANK_NMI='false')
    assert not raw.startswith(b'FAIL'),raw[:60]
    pics={}
    for item in raw.split(b'PIC1466')[1:]:
        part,*data=item.split(b'POSE1466')
        n,p=part.split(b' ',1)
        pics[int(n)]=p
        for b in data:
            f=int(b.split(b' ',1)[0])
            if key=='old':
                a,h=b.split(b'HISTORY')
                events,png=h.split(b'\x89PNG',1)
                target=tmp/str(f)
                target.mkdir(exist_ok=True)
                (target/'events').write_bytes(events)
                (target/'dqk.trace').write_bytes(a+b'\x89PNG'+png)
            else:(tmp/f'p{f}.trace').write_bytes(b)
    for i in frames:(tmp/f'ref{i}.png').write_bytes(pics[i+2])
    print(key,len(pics))
def rtl(key,n):
    crc,s,g=CASES[key]
    tmp=OUT/key
    print(key,n,flush=True)
    if key=='old':
        import battle1451 as old
        old.ROOT=tmp/str(n)
        old.BOARD=BASE/'m5u/compact'
        old.ROM=rom(crc)
        old.rtl()
        return
    import scene_fps1439 as prior
    import test_fps1440 as test
    name=f'p{n}'
    shutil.copytree(BASE/'cool/board',tmp/'cool',dirs_exist_ok=True)
    with patch.multiple(prior,root=tmp,key=name,SAVE=save(crc,s,g),rom=lambda _:rom(crc),replay=lambda *args:None):
        prior.baseline()
    def fetch(k):
        import rows_cart1466 as rows
        return tmp,rows.pattern(key,n)
    with patch.multiple(test,ROOT=tmp,source=fetch,ARM=tmp,RAM=test.RAM.replace('wire blank;', 'wire [8:0] blank;')):
        test.replay(name)
if __name__=='__main__':
    if len(sys.argv)>1:snapshots(sys.argv[1])
    else:
        import traceback
        for key in ('end','old','attack'):
            for n in FRAMES[key]:
                try:rtl(key,n)
                except Exception:traceback.print_exc()
