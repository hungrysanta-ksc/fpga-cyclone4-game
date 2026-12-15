-- SPDX-License-Identifier: MIT
-- Switch only after the 65816 aborts. Never set PC or repair display memory.
local canceled,started,blank,disabled=false,false,false,false
local hand=assert(io.open(BASE.."switch.log","w"))
local function log(s)
 hand:write(s," ",g," ",now(),"\n");hand:flush()
end
local function watch(fn,...)
 emu.addMemoryCallback(function(...)if started then return fn(...) end end,...)
end
local function watchEvent(fn,...)
 emu.addEventCallback(function(...)if started then return fn(...) end end,...)
end
assert(loadfile(BASE.."legacy.lua"))(BASE,watch,watchEvent)
local edge,pending,held=0,0,0
local function cancel()
 assert(not canceled);canceled=true;log("abort")
end
emu.addMemoryCallback(function(a,v)
 if canceled and not started then
  if a==0x2100 and v==128 then blank=true;log("blank") end
  if a==0x420c and v==0 then disabled=true;log("hdma_off") end
 end
end,cb.write,0x2100,0x420c)
emu.addMemoryCallback(function(a)
 if not canceled or started then return end
 if a==0x6001 then
  edge=edge+1
  if edge<=2 then log("stop");return 128 end
  if edge==4 and CASE=="reblock" then log("again");return 128 end
  log("released");return 0
 end
 pending=pending+1
 if pending<=2 then log("busy");return 1 end
 log("empty");return 0
end,cb.read,0x6000,0x6001)
emu.addMemoryCallback(function()
 if not (canceled and blank and disabled and pending==3 and edge==4 and CASE~="reblock") then
  log("invalid");emu.stop(1);return
 end
 started=true;log("entry")
end,cb.exec,0x8000,0x8000)

emu.addEventCallback(function()
 if CASE=="reblock" and edge==4 and not started then
  held=held+1
  if held==3 then
   log("blocked")
   local result=assert(io.open(BASE.."result.json","w"))
   result:write('{"blocked":true}');result:close()
   emu.stop(0)
  end
 end
end,emu.eventType.endFrame)
