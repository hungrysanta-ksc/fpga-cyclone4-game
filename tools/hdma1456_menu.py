# SPDX-License-Identifier: MIT
"""Exercise 1456's shipped LAG receiver through pad, menu, restore and STOP."""
import json
import os
import subprocess
import sys
from pathlib import Path
import column_fps1435 as base
from hdma1456 import ROOT,PROBES,DEST,sha

LUA=r'''
local stage=0
local target=@TARGET@
local stop=@HALT@
local entered,returned,halted
local armed,menu_reads=0,0
local regs={}
local function shadow() return emu.read(0x3c06,emu.memType.snesWorkRam) end
emu.addMemoryCallback(function(a,v)
 regs[a]=v
end,emu.callbackType.write,0x4340,0x4344)
emu.addMemoryCallback(function(a,v)
 local st=emu.getState()
 record(st,'enable',v)
 record(st,'line',st['ppu.scanline'])
 if v==18 then
  assert(regs[0x4340]==3 and regs[0x4341]==13 and regs[0x4342]==0 and regs[0x4344]==127)
  assert(shadow()==18)
  assert(st['ppu.scanline']>=225)
  if stage==2 then
   assert(regs[0x4343]==0x65+((target-1)&1)*128)
   stage=3
  else
   armed=armed+1
   assert(regs[0x4343]==0x65+((armed-1)&1)*128)
  end
 else
  assert(v==0)
  if stage==1 then
   assert(shadow()==18)
   stage=2
  end
 end
end,emu.callbackType.write,0x420c,0x420c)
emu.addMemoryCallback(function(a,v)
 local st=emu.getState()
 record(st,'request',v)
 if v==1 then
  assert(gen==target and stage==0)
  entered=st.frameCount
  stage=1
 elseif v==5 then
  assert(not stop and stage==3)
  returned=st.frameCount
  stage=4
 else error('unexpected menu request') end
end,emu.callbackType.write,0x7002,0x7002)
local function pads(a,v)
 if gen==target and stage==0 then return a==0x4218 and 0x30 or 0 end
 if stage==2 and not stop and a==0x4219 then
  menu_reads=menu_reads+1
  record(emu.getState(),'pad',menu_reads)
  return menu_reads==3 and 128 or 0
 end
 return 0
end
'''


def source(d,gen,stop):
    src=base.script(d,'dense')
    def edit(before,after):
        nonlocal src
        assert src.count(before)==1,before
        src=src.replace(before,after)
    edit('local until_tick=0',LUA.replace('@TARGET@',str(gen)).replace('@HALT@',str(stop).lower())+'\nlocal until_tick=0')
    edit('if #queue>0 or finished or shown then return end','''if #queue>0 or finished or shown then return end
 if gen==target and (stage<4 or st.frameCount<=returned+2) then return end''')
    edit('if a==0x6001 then','''if a==0x6002 then return stage==1 and 1 or 0 end
 if a==0x6001 then
  if stop and stage==2 and emu.getState().frameCount>entered+9 then
   halted=emu.getState().frameCount
   record(emu.getState(),'stop',halted)
   return 128
  end''')
    edit('function()return 0 end,emu.callbackType.read,0x4218','pads,emu.callbackType.read,0x4218')
    edit('if shown and st.frameCount>shown then', """local afterB=returned and st.frameCount==returned+1
 if afterB or (shown and st.frameCount>shown) then""")
    edit("local f=open(gen..'.rgb','wb')","local f=open(afterB and 'resume.rgb' or gen..'.rgb','wb')")
    edit("if finished then log:close();emu.stop(0) end",'''if halted and st.frameCount>halted+2 then
  assert(gen==target and stage==2 and armed==target and shadow()==18)
  record(st,'stopped',gen)
  log:close()
  emu.stop(0)
 end
 if finished then
  assert(not stop and returned and gen==7 and stage==4 and armed==7)
  record(st,'resumed',gen)
  log:close()
  emu.stop(0)
 end''')
    return src


def run(path,gen,stop):
    d=path/('stop' if stop else f'bank{gen-1}')
    d.mkdir(parents=True,exist_ok=True)
    old=PROBES/'nes-window1455/lagfight/receiver/verified'
    feed=(old/'feed.txt').read_bytes()
    (d/'feed.txt').write_bytes(feed)
    (d/'run.lua').write_text(source(d,gen,stop))
    cart=bytearray((base.CLIENT/'sink165.sfc').read_bytes())
    program=bytes.fromhex((DEST/'sink-program.hex').read_text())
    cart[:len(program)]=program
    (d/'client.sfc').write_bytes(cart)
    with (d/'mesen.log').open('wb') as log:
        subprocess.run([base.MESEN,'--testRunner',d/'run.lua',d/'client.sfc','--timeout=25',
            '--doNotSaveSettings','--enableStdout','--snes.disableFrameSkipping=true',
            '--debug.scriptWindow.allowIoOsAccess=true','--debug.scriptWindow.scriptTimeout=30'],
            cwd=d,stdout=log,stderr=subprocess.STDOUT,timeout=60,check=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'))
    events=[line.split(',') for line in (d/'events.csv').read_text().splitlines()]
    def values(k):return [int(v) for _,key,v in events if key==k]
    requests=values('request')
    assert requests==([1] if stop else [1,5])
    n=gen if stop else 7
    assert values('stopped' if stop else 'resumed')==[n]
    acks=[bytes.fromhex(v) for _,k,v in events if k=='ack']
    assert sum(a[0]==1 for a in acks)==n
    if not stop:assert len(feed.splitlines())==len(acks)
    assert all(a[0] in (0,1) for a in acks)
    for i in range(1,n+1):
        for ext in ('rgb','wram','vram'):
            assert (d/f'{i}.{ext}').read_bytes()==(old/f'{i}.{ext}').read_bytes(),(i,ext)
    resume_digest=None
    if not stop:
        resume=(d/'resume.rgb').read_bytes()
        assert resume==(old/f'{gen}.rgb').read_bytes(),(gen,'restored display')
        resume_digest=sha(resume)
    return dict(program=sha(program),menu_requests=requests,frames=n,acks=len(acks),resume_rgb=resume_digest,
                enables=values('enable'),lines=values('line'),stop=stop)


if __name__=='__main__':
    path=ROOT/('menu'+sys.argv[1])
    result=[]
    for k,stop in ((1,False),(2,False),(2,True)):
        result.append(run(path,k,stop))
        print(result[-1],flush=True)
    (path/'result.json').write_text(json.dumps(result,indent=2)+'\n')
