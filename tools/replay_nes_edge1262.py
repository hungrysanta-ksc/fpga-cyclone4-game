# SPDX-License-Identifier: MIT
"""Run at measured ARM arrivals, or move only the initial BEGIN for the boundary test."""
from replay_nes_status1261 import (Path,sys,tempfile,shutil,ARM,SITES,cart,contents,OBSERVER,
    BEAM,AUDIT,VRAM,chain,W,instrument,snapshot,replace)
from build_nes_edge1262 import poll

REF=ARM.parent/"nes-window1261"

SITES=dict(SITES,short=(0x201c,0x205d))

def run(folder,mesen,mode,lead):
    image=cart(contents(REF/"fit01/inputs"))
    if folder.name=="poll":image=poll(image)
    elif folder.name!="old":
        from build_nes_edge1262 import optimize
        image=optimize(image)
    audit=AUDIT.replace("INJECT",str(mode in SITES).lower())
    if mode in SITES:
        a,b=SITES[mode]
        audit=replace(audit,"0x2000 or 0x3ab3",f"{a} or {b}")
    audit+='emu.addMemoryCallback(function() trace("joint") end,cb.read,0x6003,0x6003)\n'
    delay=1000 if mode=="1000" else 0
    event=instrument(lead,ARM/f"fast/sd{delay}","head")
    def timed(g,s):
        code=snapshot(event(g,s))
        if int(g)==970 and mode in ("last","own","offset"):
            # Move only E1's ready time. Both ROMs see the same shift.
            early={"own":41000,"offset":41400,"last":{6:4750,24:3100}[lead]}[mode]
            code=replace(code,"due=origin+lag[1]","due=origin+lag[1]-"+str(early))
        # A second OBJ can follow BG via the short-tile path. The old
        # $7e2f24 trace only covers the first. Audit every actual $420b.
        if folder.name=="ports":
            code=replace(code,'log528("dma",dmaLength)','''log528("dma",dmaLength)
  if visible and not packet and regs[0x4301]==24 and word(0x1226)==2 then
   local dst=2*(regs[0x2116]+256*regs[0x2117])
   local src=regs[0x4302]+256*regs[0x4303]
   if dst>=0xc000 or (dst>=0x8000 and dst<0xa000) then
    assert(regs[0x4304]==0x7f and src==(dst~0x4000) and word(0x1034)~=word(0x1032))
    for j=0,dmaLength-1 do
     assert(bytes532[dst+j]~=nil and emu.read(0x10000+src+j,emu.memType.snesWorkRam)==bytes532[dst+j])
    end
    log532("port",src,dst,dmaLength,regs[0x4304])
   end
  end''')
        return code
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)/str(lead)
        try:
            chain(W/"cpu07",wd,mesen,lead,timed,image,OBSERVER+BEAM+audit+VRAM,timeout=360)
        finally:shutil.copytree(wd,folder/f"{mode}-{lead}")

if __name__=="__main__":
    for mode in sys.argv[3].split(","):
        for lead in map(int,sys.argv[4:]):run(Path(sys.argv[1]),Path(sys.argv[2]),mode,lead)
