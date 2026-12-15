# SPDX-License-Identifier: MIT
"""Measure a static receiver with a read-only test descriptor aperture."""
from pathlib import Path
import runpy,struct,sys,tempfile
import replay_nes_gap1228 as gap
from replay_nes_receipt1232 import windows,EARLY,RETRY,split
from replay_nes_rows1238 import ROOT


class Dynamic(gap.replay.receiver.Local):
    runtime_list="list" if "--list-only" in sys.argv else ("double" if "--double" in sys.argv else "hdma")
    compact_prefix=True
    oam_tail="--oam-tail" in sys.argv

    def descriptor(self,g,bank,tiles,side,runs,needed):
        n,old=(len(self.log[i]["O"]) for i in (g,g-1))
        width=4*max(n,old)
        assert side[g-1][0]==side[g][0] and side[g-1][1][width:]==side[g][1][width:]
        hd=side[g][2][:21]
        prior=bytearray(side[g-1][2][:21])
        prior[1:3]=prior[6:8]=hd[1:3]
        assert prior==hd
        assert all(len(v)==(32 if k==1 else 16) for k,_,v in tiles)
        keys=[0x9001+32*s if k==1 else 16*s for k,s,_ in tiles]
        # Generate the checker from the independent consumer plan and
        # the two target banks, preserving the tile stream's source order.
        if g==907:
            self.banks=[needed[906].copy(),needed[905].copy()]
        live=self.banks[bank]
        required={k:v for k,v in needed[g].items() if k==(0,0) or live.get(k)!=v}
        words=[]
        for kind,slot,data in tiles:
            tag,ref=required.pop((int(kind==1),slot))
            assert tag[0]==kind and data==ref
            words.append(slot*len(ref)+(0x9001 if len(ref)==32 else 0))
        assert not required and words==keys
        live.update(needed[g])
        transfer=[run for run in runs if run[0]==0]
        transfer.append((2,0,side[g][1][:width]))
        head=struct.pack("<5H",g-904,len(keys),int.from_bytes(hd[1:3],"little"),n,old)
        body=b"".join(head+struct.pack(f"<{len(keys)}H",*v) for v in (keys,words))
        return transfer,body+hd

    def monitors(self,lua):
        marker="  load(0x2800,file:read(n));runs={}"
        assert lua.count(marker)==1
        lua=lua.replace("local base=...","local commands,hd; local base=...")
        lua=lua.replace(marker,"  local raw=file:read(n);commands=raw:sub(1,-22);hd=raw:sub(-21);runs={}")
        return lua.replace(" check=function()", """
 count=function()return commands:byte(3) end,
 scroll=function()return hd end,
 key=function(a)
  assert(accept_poll and emu.getState().masterClock-start>=ready)
  local i=a-0x428000
  local b=i%128
  assert(b<#commands//2)
  local v=commands:byte(1+b+(i//128)*(#commands//2))
  if CORRUPT and g==907 and i==138 then v=v~1 end
  if SLOT_FAULT and g==970 and i==140 then v=v~16 end
  return v
 end,
 check=function()
  local function word(a)
   return emu.read(a,mt.snesWorkRam)+256*emu.read(a+1,mt.snesWorkRam)
  end
  for j=1,#runs-1 do
   assert(word(0x1c00+2*(j-1))==runs[j][2]//2,"bad slot")
   assert(word(0x1c40+2*(j-1))==#runs[j][3],"bad size")
  end
  if HDMA then
   for i=1,21 do assert(emu.read(0x13ff+(DOUBLE and (g%2)*32 or 0)+i,mt.snesWorkRam)==hd:byte(i),"bad scroll "..g.." "..i) end
  end""")

    def instrument(self,script):
        if self.oam_tail:
            assert self.runtime_list=="double"
            marker="bind(cb.read,0x6060,0x6060,function()"
            assert script.count(marker)==1
            script=script.replace(" side.check()"," assert(received==g)")
            script=script.replace(marker,"""local received
bind(cb.read,0x606c,0x606c,function()
  if stopped then assert(not shown and not next(ack));return 0 end
  assert(closed and not shown and received~=g)
  received=g
  side.check()
  return 1
end)
"""+marker)
        flags=dict(SLOT_FAULT="--slot-fault" in sys.argv, TRACE_KEYS="--keys" in sys.argv,
                   DOUBLE=self.runtime_list=="double", HDMA=self.runtime_list!="list",
                   CORRUPT="--corrupt" in sys.argv)
        params=";".join(f"{k}={str(v).lower()}" for k,v in flags.items())+"\n"
        script=script.replace("local done=false","local done,finish=false,false")
        script=script.replace("if done then return end","if done then return end; if finish and a~=0x210d then if kind==cb.read then return a==0x6060 and 1 or 0 end;return end")
        script=script.replace("local function fill", """local records=assert(io.open(BASE.."list.log","w"))
local opened,ended,reads,slot,target,pos
local function fill""")
        script=script.replace("assert(loadfile(BASE..\"dma.lua\"))", """
bind(cb.read,0x428000,0x4280ff,function(a)
 assert(closed and not shown)
 opened=opened or now();ended=now();reads=reads or 0
 if TRACE_KEYS then records:write(g," K ",now()," ",a," ",side.key(a),"\\n") end
 local j=reads%4
 if j==2 and a==0x428000+(reads//4)*2 and reads>=22 then
  -- A non-adjacent key is read again as the next range head.
  reads=reads-2;j=0
 end
 assert(a==0x428000+(reads//4)*2+j%2+(j//2)*128,"word order")
 reads=reads+1
 return side.key(a)
end)
bind(cb.write,0x210d,0x210e,function(a,v)
 if not target then return end
 local l=emu.getState()["ppu.scanline"]
 assert(pos<16 and a==0x210d+(pos%4)//2 and v==slot:byte(2+5*(pos//4)+pos%4),"HDMA data "..target.." "..pos)
 records:write(target," H ",now()," ",l," ",a," ",v,"\\n");records:flush()
 pos=pos+1
 if finish and pos==16 then done=true;emu.stop(0) end
end)
assert(loadfile(BASE.."dma.lua"))""")
        script=script.replace(" side.check()", """ side.check()
 assert(opened and ended and reads==4*(5+side.count()))
 records:write(g," L ",opened," ",ended," ",reads,"\\n");records:flush()
 opened=nil;ended=nil;reads=0
 if HDMA then
  assert(not target or pos==16,"incomplete HDMA "..g.." "..tostring(pos))
  target=g;slot=side.scroll();pos=0
 end""")
        if self.oam_tail:
            if "--source-beats" in sys.argv:
                script=script.replace("local opened,ended,reads,slot,target,pos", """local opened,ended,reads,slot,target,pos
local original_read=side.read
side.read=function(a)
 local v=original_read(a)
 records:write(g," S ",now()," ",a," ",v,"\\n")
 return v
end""")
            script=script.replace("bind(cb.read,0x428000", """bind(cb.write,0x2104,0x2104,function(a,v)
 if closed and not shown then records:write(g," O ",now()," ",v,"\\n") end
end)
bind(cb.read,0x428000""")
        return params+script.replace("events:close();done=true;emu.stop(0)","events:close();if HDMA then finish=true else done=true;emu.stop(0) end")


if __name__=="__main__":
    if "--resident" in sys.argv:
        from board_nes_resident1245 import normal
        normal(Dynamic)
    elif "--restart" in sys.argv:
        from replay_nes_restart1244 import Fast
        Dynamic.recovery=Fast
    elif "--recovery" in sys.argv:
        from replay_nes_recover1243 import Recovery
        Dynamic.recovery=Recovery
    gap.replay.receiver.Local=Dynamic
    gap.windows=windows
    gap.OFFSET=(RETRY if "--retry" in sys.argv else EARLY)+3401
    sys.argv.extend(["--map","--length","--reuse"])
    run=gap.replay.replay
    with tempfile.TemporaryDirectory() as t:
        split(ROOT/"loop"/("chain03" if "--retry" in sys.argv else "chain04"),Path(t),6)
        gap.replay.replay=lambda folder,mesen,out:run(Path(t),mesen,out,share=True)
        try:
            runpy.run_module("replay_nes_lead1230",run_name="__main__")
        except ValueError as exc:
            reject=970 if "--slot-fault" in sys.argv else 907
            if not {"--corrupt","--slot-fault"}.intersection(sys.argv) or not str(exc).endswith(f"CPU rejected {reject}"):
                raise
            trace=Path(sys.argv[1])/"s1-p6-c1"
            assert [int(q.split()[0]) for q in (trace/"events").read_text().splitlines()]==list(range(907,reject))
            assert not any(q.startswith(f"{reject} ") for q in (trace/"dma-events").read_text().splitlines())
        else:
            assert not {"--corrupt","--slot-fault"}.intersection(sys.argv)
