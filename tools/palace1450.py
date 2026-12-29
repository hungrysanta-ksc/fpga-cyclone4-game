# SPDX-License-Identifier: MIT
"""Revisit the palace from the user's COOL Rev.1 slot, with Mesen."""
from collections import defaultdict
from pathlib import Path
from zlib import crc32
import sys,io
from test_fps1440 import PALACE
import scene_fps1439 as prior
from prepare_cart1449 import OUT as BEFORE
from scene_fps1440 import LOG
ROOT=BEFORE.parent/'nes-window1450'/'palace'
ROUTES={'south':"down=frame>=3570,a=frame>=3700 and frame%90<5",
        'right':'right=frame>=3570 and frame<3605,up=frame>=3605 and frame<3625,a=frame>=3630 and (frame-3630)%90<5',
        'zhang':"down=frame>=3570 and frame<4180 or frame>=4800 and frame<5600,a=frame>=4200 and (frame<4980 or frame>=5600) and (frame-4200)%90<5",
        'guard':"down=frame>=3570 and frame<3588,right=frame>=3588 and frame<3618,a=frame>=3630 and (frame-3630)%90<5"}
SHOTS=(('right',3980),('south',4290),('zhang',5340))

def lua(route):
    src=(PALACE/'tests/nes-functional/snap.lua').read_text()
    cmd='{a=frame>=@DELAY@ and (frame-@DELAY@)%@PERIOD@<5}'
    return prior.change(src,cmd,'(frame<3560 and '+cmd+' or {'+ROUTES[route]+'})')

def run(key,route,f=4290,step=30):
    src=lua(route)
    log=LOG.replace(" if frame>=3568 then",f''' if frame>=3480 and frame%{step}==0 then
  local p=emu.takeScreenshot()
  out:write("PNG ",frame," ",#p,"\\n",p)
 end
 if frame>=3560 then''')
    log=log.replace("if k<8192 and s",'''if k<8192 then
   local q=emu.convertAddress(k,m.nesPpuMemory,emu.cpuType.nes)
   out:write('W ',frame,' ',s['ppu.scanline'],' ',q.address,' ',v,'\\n')
  end
  if k<8192 and s''')
    log=log.replace('if frame>=3560 then','''if frame==3560 then
  local row={}
  for i=0,65535 do row[#row+1]=string.char(emu.read(i,m.nesChrRam)) end
  out:write('CHR\\n',table.concat(row))
 end
 if frame>=3560 then''')
    folder=ROOT/'tests/nes-functional'
    folder.mkdir(exist_ok=True,parents=True)
    (folder/(key+'.lua')).write_text(src[:src.index('local function dump')]+log)
    prior.ref.ROOT=ROOT
    assert crc32(prior.rom('ten').read_bytes())==0xe0b5fb0c
    prior.ref.run_script(key,prior.rom('ten'),key,ROOT,disable_db=True,HEX=prior.SAVE.read_bytes()[36:].hex(),FRAME=f,DELAY=300,PERIOD=90,HKROM="false",SU="false",BLANK_NMI="false")
    events(key)

def events(key):
    fp=io.BytesIO((ROOT/(key+'.trace')).read_bytes())
    rows=defaultdict(list)
    while line:=fp.readline():
        if line.startswith(b'PNG '):
            _,fr,sz=line.split()
            (ROOT/(key+fr.decode()+'.png')).write_bytes(fp.read(int(sz)))
        elif line.startswith(b'CHR'):
            rows['chr']=fp.read(65536)
        else:
            k,fr,*q=line.split()
            rows[int(fr),k.decode()].append(q)
    return rows


def snap(route,f):
    key=route+str(f)
    d=ROOT/'tests/nes-functional'
    d.mkdir(exist_ok=True,parents=True)
    (d/(key+'.lua')).write_text(lua(route))
    prior.ref.ROOT=ROOT
    return prior.ref.run_script(key,prior.rom('ten'),key,ROOT,disable_db=True,HEX=prior.SAVE.read_bytes()[36:].hex(),FRAME=f,DELAY=300,PERIOD=90,HKROM="false",SU="false",BLANK_NMI="false")

def pair():
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda p:snap(*p),SHOTS))


def rtl(keys,trial=False):
    import shutil
    from unittest.mock import patch
    import test_fps1440 as test
    dst=ROOT/('fixed' if trial else 'capture')
    dst.mkdir(exist_ok=True)
    if not trial:shutil.copytree(test.ARM/'cool',ROOT/'cool',dirs_exist_ok=True)
    ram=test.RAM.replace('wire blank;', 'wire [8:0] blank;') if trial else test.RAM
    def fetch(key):
        data=(ROOT/(key+'.trace')).read_bytes().split(b'\n',1)[1]
        assert '# WRITE ' not in (ROOT/(key+'-vsim.log')).read_text(errors='replace')
        return ROOT,data[4384+12+8192:4384+12+8192+65536]
    for key in keys:
        if not (ROOT/(key+'-pins.txt')).exists():
            with patch.multiple(prior,root=ROOT,key=key,replay=lambda *args:None):
                prior.baseline()
        with patch.multiple(test,ROOT=dst,source=fetch,ARM=dst if trial else ROOT,RAM=ram):
            if trial or key!='zhang5340':
                test.replay(key)
            else:
                try:test.replay(key)
                except AssertionError:
                    log=(dst/'replay-1338-zhang5340-vsim.log').read_text(errors='replace')
                    assert 'valid=0 errors=0000800' in log
                    print('rejected',key,flush=True)
                else:raise AssertionError('Expected overflow in baseline Zhang Fei')


def counts(r,f,mark=3):
    # Only models the original slot's vertical mirroring and 16-line splits.
    # CHR selector 3 switches late on the first scanline, including column 2.
    # The restored PPU pin captures independently verify this model.
    tv,ctrl,mir,t=r[f,'N'][0]
    tv=int(tv)
    nt=bytes.fromhex(t.decode())
    ox=(tv&31)+((tv>>5)&32)
    oy=((tv>>5)&31)*8+(tv>>12)
    banks={k:[int(v) for y,d,b,v in r[f-1,'B'] if int(b)==k][-15:] for k in (2,3)}
    if any(len(b)!=15 for b in banks.values()) or int(mir)!=0 or not int(ctrl)&16:return []
    rows=[]
    for s in range(8,232):
        y=((oy+s)%240)//8
        row=[]
        for i in range(33):
            j=(ox+i)&63
            x=j&31
            a=(j>>5)*1024
            tile=nt[a+32*y+x]
            at=(nt[a+960+(y//4)*8+x//4]>>((x&2)+2*(y&2)))&3
            if tile<128:
                prev=(tile>=64 and s%16==0 and i<mark)
                tag=64*banks[2+tile//64][s//16-int(prev)]+tile%64
            else:
                tag=tile+256
            if not any(r['chr'][16*tag:16*tag+16]):tag=-1
            row.append((tag,at))
        if not rows or rows[-1][1]!=row:rows.append((s,row))
    return rows

def model(key,fr):
    r=events(key)
    mem=bytearray(r['chr'])
    for i in range(3560,fr):
        for y,k,v in r[i,'W']:
            mem[int(k)]=int(v)
    r['chr']=mem
    rows=counts(r,fr)
    print(key,fr,len(rows),[s for s,row in rows])
    for (s,a),(t,b) in zip(rows,rows[1:]):
        diff=[(x,old,new) for x,(old,new) in enumerate(zip(a,b)) if old!=new]
        if len(diff)<=3:print('diff',s,t,diff)
    return r,rows

if __name__=='__main__':
    if sys.argv[1]=='scenes':
        for route,stop,step in [('right',4290,30),('south',4740,30),('zhang',6240,60),('guard',4060,30)]:
            run(route,route,stop,step)
        pair()
    elif sys.argv[1]=='run':run(sys.argv[2],sys.argv[3],*map(int,sys.argv[4:]))
    elif sys.argv[1]=='pair':pair()
    elif sys.argv[1]=='rtl':rtl(sys.argv[2:])
    elif sys.argv[1]=='fixed':
        rtl(sys.argv[2:],True)
        rtl(['zhang5340'])
    elif sys.argv[1]=='model':
        for key,fr in SHOTS:model(key,fr)
