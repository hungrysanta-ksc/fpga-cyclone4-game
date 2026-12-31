# SPDX-License-Identifier: MIT
from battle1466 import *
from scene_fps1440 import LOG
import palace1450 as prior

def trace(key):
    game,state,tmp,d,src=source(key)
    log=LOG.replace("if frame<3440 then","if not restored then").replace("if frame>=3568 then", """if frame==1 then
  local row={}
  for i=0,65535 do row[#row+1]=string.char(emu.read(i,m.nesChrRam)) end
  out:write('CHR\\n',table.concat(row))
 end
 if frame>1 then""")
    log=log.replace("if k<8192 and s",'''if k<8192 then
   local q=emu.convertAddress(k,m.nesPpuMemory,emu.cpuType.nes)
   out:write('W ',frame,' ',s['ppu.scanline'],' ',q.address,' ',v,'\\n')
  end
  if k<8192 and s''')
    (d/'rows.lua').write_text(src+log)
    ref.run_script('rows',game,'rows',tmp,disable_db=True,HEX=state.hex(),FRAME=880,SU='false',HKROM='false',BLANK_NMI='false')

def data(key):
    prior.ROOT=OUT/key
    return prior.events('rows')

def pattern(key,n):
    r=data(key)
    mem=bytearray(r['chr'])
    for f in range(1,n+1):
        for y,a,v in r[f,'W']:mem[int(a)]=int(v)
    return bytes(mem)

if __name__=='__main__':
    for k in ['end','attack']:trace(k)
