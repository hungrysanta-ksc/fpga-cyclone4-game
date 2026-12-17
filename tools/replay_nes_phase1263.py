# SPDX-License-Identifier: MIT
"""Matched STOP/recovery replay. Perturb only the next input and controller ready time."""
from replay_nes_edge1262 import (Path,sys,tempfile,shutil,ARM,cart,contents,OBSERVER,
    BEAM,AUDIT,VRAM,chain,W,instrument,snapshot,replace)

ROOT=ARM.parent
BASE={1261:ROOT/"nes-window1261",1262:ROOT/"nes-window1262/fix"}

PAD="""do
 local out=assert(io.open(ROOT..'/pad.csv','w'))
 out:write("clock,frame,line,event,value\\n")
 local function log(name,v)
  local st=emu.getState()
  out:write(string.format('%d,%d,%d,%s,%d\\n',st.masterClock,st.frameCount,st['ppu.scanline'],name,v))
  out:flush()
 end
 local probe=false
 checkedMem527(function() probe=true end,emu.callbackType.exec,0x7e362f)
 checkedMem527(function(a,v)
  if not probe then return end
  probe=false
  if commits==1 and (v & 0x81)==0 and emu.getState()['ppu.scanline']<HOLD then
   log('hold',v)
   return v | 1
  end
 end,emu.callbackType.read,0x4212,0x4212)
 checkedMem527(function(a,v)
  if commits==1 and a==0x4218 then log('read',0) end
  return 0
 end,emu.callbackType.read,0x4218,0x4219)
 checkedMem527(function(a,v) if commits==1 then log('send',v) end end,emu.callbackType.write,0x6003,0x6003)
end"""

PORTS="""log528("dma",dmaLength)
  if visible and regs[0x4301]==24 and word(0x1226)==2 then
   local dst=2*(regs[0x2116]+256*regs[0x2117])
   local src=regs[0x4302]+256*regs[0x4303]
   if dst>=0xa000 and dst<0xb000 then
    log532("mapport",src,dst,dmaLength,regs[0x4304])
   elseif not packet and (dst>=0xc000 or (dst>=0x8000 and dst<0xa000)) then
    assert(regs[0x4304]==0x7f and src==(dst~0x4000) and word(0x1034)~=word(0x1032))
    for j=0,dmaLength-1 do
     assert(bytes532[dst+j]~=nil and emu.read(0x10000+src+j,emu.memType.snesWorkRam)==bytes532[dst+j])
    end
    log532("port",src,dst,dmaLength,regs[0x4304])
   end
  end"""

def run(root,mesen,v,lead,case):
    delay,hold=map(int,case.split("-"))
    dest=root/f"{v}-{lead}-{case}"
    assert not dest.exists() and 0<=hold<225 and delay>=0
    image=cart(contents(BASE[v]/"fit01/inputs"))
    audit=AUDIT.replace("INJECT","false")
    audit+='emu.addMemoryCallback(function() trace("joint") end,cb.read,0x6003,0x6003)\n'
    event=instrument(lead,ARM/"fast/sd0","head")
    def timed(g,s):
        code=snapshot(event(g,s))
        if int(g)==970:
            code=replace(code,"rpc=function()",f"assert(#lag==100 and lag[51]==1215951)\nlag[51]=lag[51]+{delay}\nrpc=function()")
            code=replace(code,"checkedMem527(function(a,v)return 0 end,emu.callbackType.read,0x4218,0x4219)",PAD.replace("HOLD",str(hold)))
        return replace(code,'log528("dma",dmaLength)',PORTS)
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)/str(lead)
        try:
            chain(W/"cpu07",wd,mesen,lead,timed,image,OBSERVER+BEAM+audit+VRAM,timeout=360)
        finally:shutil.copytree(wd,dest)

if __name__=="__main__":
    for case in sys.argv[5:]:
        print(sys.argv[3:5],case,flush=True)
        run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),case)
