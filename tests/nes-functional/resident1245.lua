-- SPDX-License-Identifier: MIT
-- Cold reset runs the actual board loader before dispatch. Do not seed the
-- receiver WRAM or replace any CPU register at the direct/legacy boundary.
local direct=false
local audit=assert(io.open(BASE.."passes.log","w"))
local q=assert(io.open(BASE.."queue.bin","rb"))
local front=assert(q:read(45)):sub(9)
q:close()
local function audit_pc(pc)
 audit:write(string.format("%x %d\n",pc,emu.getState().masterClock));audit:flush()
end
for _,pc in ipairs({0x8000,0x8028,0x9b60,0xa000,0x9b00,0x7e2000}) do
 emu.addMemoryCallback(function()
  audit_pc(pc)
  if pc==0xa000 then
   assert(not direct)
   direct=true
  elseif pc==0x9b00 and DAMAGE then
   local a=0x3ab3
   emu.write(a,emu.read(a,mt.snesWorkRam)~1,mt.snesWorkRam)
  end
 end,cb.exec,pc,pc)
end
local function boot_read(a)
 if direct then return end
 if a==0x41040c then return 0x40 end
 if a>=0x400000 then return front:byte(a-0x400000+1) end
 if a==0x6000 then return 1 end
 if a==0x6004 then return #front end
 return 0
end
for _,r in ipairs({{0x6000,0x6005},{0x400000,0x400024},{0x41040c,0x41040c}}) do
 emu.addMemoryCallback(boot_read,cb.read,r[1],r[2])
end
