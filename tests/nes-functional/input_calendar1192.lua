-- SPDX-License-Identifier: MIT
-- Same master-clock origin as the continuous SNES replay. Source line timing
-- is a PPU-cadence fixture. A later capture may not replace a pending one.
local base,ticks=...
local cfg=assert(loadfile(base.."calendar.lua"))()
local log=assert(io.open(base.."input-calendar","w"))
local period,collection,lead=cfg.period,cfg.collection,cfg.lead
local previous,older,now,previous_map
local boot_origin
local function ceildiv(a,b) return (a+b-1)//b end
local function dispatch(g,old_bus,ack,source,overlap,first,old)
 local temp=base.."request-"..g..".tmp"
 local f=assert(io.open(temp,"w"))
 f:write(table.concat({g,old_bus,ack,source,overlap and 1 or 0,first and 1 or 0,
  old and old.op3 or 0,old and old.op7 or 0,old and old.cold and 1 or 0}," "));f:close()
 assert(os.rename(temp,base.."request-"..g))
 local response
 repeat response=io.open(base.."reply-"..g,"r") until response
 local answer=response:read("*a");response:close()
 assert(answer:sub(1,5)~="ERROR",answer)
 local numbers={}
 for value in answer:gmatch("%d+") do numbers[#numbers+1]=tonumber(value) end
 assert(#numbers==(g==976 and 2 or 7),answer)
 return table.unpack(numbers)
end
local function available_at(capture,source_release,after_old_ea)
 local next_ready=capture+period
 local admissible=math.max(source_release+lead,after_old_ea or 0)
 if next_ready-collection<admissible then
  next_ready=next_ready+ceildiv(admissible-(next_ready-collection),period)*period
 end
 return next_ready
end
return {
 receive=function(g,beam)
  local frame=assert(cfg.frames[g])
  local admit=older and older.ea or 0
  if previous and not cfg.banked then admit=math.max(admit,previous.checked) end
  local capture=previous and available_at(previous.capture,previous.release,admit) or beam
  if cfg.fixed_floor and frame.fixed>0 then
   boot_origin=boot_origin or (beam-cfg.frames[907].fixed)
   local requested=frame.fixed+boot_origin
   assert((requested-capture)%period==0,"inconsistent source grid")
   capture=math.max(capture,requested)
  end
  if cfg.pair then
   local mine=base.."source-"..g
   local f=assert(io.open(mine..".tmp","w"));f:write(capture);f:close()
   assert(os.rename(mine..".tmp",mine))
   local peer
   repeat peer=io.open(base.."common-"..g,"r") until peer
   local common=math.max(capture,assert(tonumber(peer:read("*a"))));peer:close()
   assert((common-capture)%period==0,"inconsistent PPU epochs")
   capture=common
  end
  if frame.fixed>0 and not cfg.fixed_floor then
   boot_origin=boot_origin or (beam-cfg.frames[907].fixed)
   local fixed=frame.fixed+boot_origin
   assert(fixed>=capture and (fixed-capture)%period==0,"fixed source opportunity not admissible")
   capture=fixed
  end
  local reader=previous and previous.tile_ready or capture
  local same_page=cfg.banked and older or previous
  if cfg.banked and not older then same_page=nil end
  assert(not same_page or capture-collection>=same_page.checked,"new capture overwrote an unverified row page")
  local producer=cfg.banked and capture or math.max(capture,reader)
  local source_return=producer+frame.raw_release
  local prev_end=previous and previous.ea or beam
  local old_bus=previous and math.max(previous.checked,previous.tile_ready,previous.map+ticks(20)+ticks(19)) or capture
  local old_ack=previous and previous.ack or capture
  local first_d0,end_d2,prepare,commit,at,confirmed,early=dispatch(g,old_bus,old_ack,producer,
   cfg.overlap and previous~=nil and not previous.cold,not previous,previous)
  prev_end=confirmed
  if previous then previous.ea=prev_end end
  assert(first_d0>=(cfg.streaming and capture-collection or capture) and end_d2<=prepare and prepare>=prev_end and prepare<commit)
  assert(not previous or previous.release+lead<=capture-collection)
  assert(source_return>=capture)
  -- With a streaming source the linked ARM validates the last D2 on this
  -- timeline. The older baseline includes a separate complete SPI drain.
  -- Original memory ownership and the validated COMMIT both bound scan start.
  local earliest_output=cfg.streaming and source_return or producer+frame.baseline
  local front=math.max(at,earliest_output)
  local overlap_saved=math.max(0,prev_end-first_d0)
  now={g=g,capture=capture,release=source_return,tile_ready=front+frame.tile,checked=front+frame.scan,prev_ea=prev_end}
  log:write(table.concat({g,beam,capture,capture-collection,source_return,prev_end,
   old_bus,old_ack,early,first_d0,end_d2,prepare,commit,front,front+frame.scan,
   now.tile_ready,overlap_saved},' '),"\n");log:flush()
  return front+frame.scan,front-frame.old_input
 end,
 map_return=function(t,recover) previous_map=t end,
 output_return=function(op,t) if op==3 then now.op3=t else now.op7=t end end,
 retire=function(shown,ack,recover)
  now.map=assert(previous_map)
  now.show=shown
  now.ack=ack
  now.ea=ack+ticks(7)+ticks(20)
  now.cold=recover
  if now.g==975 then
   local old_bus=math.max(now.checked,now.tile_ready,now.map+ticks(20)+ticks(19))
   dispatch(976,old_bus,ack,ack,false,false,now)
  end
  older=previous
  previous=now;previous_map=nil
 end
}
