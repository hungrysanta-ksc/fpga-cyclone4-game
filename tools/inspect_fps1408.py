from play_fps1408 import *
ref.ROOT=OUT
tpl=OUT/'tests/nes-functional/play1102.lua'
s=tpl.read_text()
s=s.replace('local history={}', '''local ring={}
local step=0
local function inst(a)
 if frame<23 then return end
 local st=emu.getState()
 step=step+1
 ring[step%128]=string.format("%04x %02x %02x %02x %02x %02x %02x %02x",a,emu.read(a,m.nesMemory),st['cpu.a'],st['cpu.x'],st['cpu.y'],st['cpu.sp'],emu.read(0x507,m.nesMemory),emu.read(0x8000,m.nesMemory))
 if frame>=24 and a==0x0502 then
  for i=1,128 do out:write(ring[(step+i)%128] or "",'\\n') end
  out:close();emu.stop(0)
 end
end
emu.addMemoryCallback(inst,emu.callbackType.exec,0,65535)
local history={}''').replace('local m=emu.memType','m=emu.memType')
q=OUT/'tests/nes-functional/halt.lua'
q.write_text(s)
ref.run_script('entry',rom('jp'),'halt',OUT,disable_db=True,FRAME=300,HKROM='false',SU='false',WORLD1='false',BLANK_NMI='false',PICK='false',ADVANCE=0)
