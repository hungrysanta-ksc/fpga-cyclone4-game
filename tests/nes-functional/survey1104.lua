-- Short reference run to prioritize missing layouts. Ranges alone do not prove gameplay.
local out=assert(io.open(@OUT@,'wb'))
local m=emu.memType
local mapper,frame,mask,active=@MAPPER@,0,0,0
local n,lo,hi,config,chr,prg,irq=0,0,0,0,0,0,0
local selectreg,mirror,protect,first=0,0,0,0
emu.addMemoryCallback(function(a,v) mask=v end,emu.callbackType.write,0x2001,0x2001)
emu.addMemoryCallback(function(a,v)
 if a<0x7000 then lo=lo+1 else hi=hi+1 end
end,emu.callbackType.write,0x6000,0x7fff)
emu.addMemoryCallback(function(a,v)
 n=n+1
 if mapper==4 then
  local p=a&0xe001
  if p==0x8000 then selectreg=v&7
  elseif p==0x8001 then
   if selectreg<6 then chr=math.max(chr,v) else prg=math.max(prg,v&63) end
  elseif p==0xa000 then mirror=mirror|(1<<(v&1))
  elseif p==0xa001 then protect=protect+1
  elseif p==0xe001 then irq=irq+1 end
 elseif mapper==5 then
  if a>=0x5120 and a<=0x512b then chr=math.max(chr,v) end
  if a>=0x5114 and a<=0x5117 then prg=math.max(prg,v&127) end
  if a==0x5104 then config=config|(1<<(v&3)) end
  if a==0x5204 and v>=128 then irq=irq+1 end
 end
end,emu.callbackType.write,mapper==5 and 0x5000 or 0x8000,mapper==5 and 0x5fff or 0xffff)
emu.addEventCallback(function()
 emu.setInput({start=frame>=90 and frame<640 and frame%101<5,a=frame>=140 and frame%61<5},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if (mask&24)~=0 then
  active=active+1
  if first==0 then first=frame end
 end
 if frame==1200 then
  out:write(table.concat({frame,first,active,n,lo,hi,mirror,protect,irq,chr,prg,config,
    emu.getMemorySize(m.nesSaveRam),emu.getMemorySize(m.nesWorkRam)},' '),'\n',emu.takeScreenshot())
  out:close();emu.stop(0)
 end
end,emu.eventType.endFrame)
