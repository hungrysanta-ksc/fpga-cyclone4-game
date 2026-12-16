# SPDX-License-Identifier: MIT
"""Run the 1279 ARM link against paired 65816 programs with packet-ownership monitoring."""
import sys
from unittest.mock import patch
from stage_nes_joint1280 import ROOT,PREV,OLD
from run_nes_joint1279 import test,Meter,Queue,profile77
import run_nes_joint1279 as prev

CHECK="""
local held=false
local function heldAt(addr,fn)
 emu.addMemoryCallback(fn,emu.callbackType.exec,addr,addr)
end
heldAt(0x7e3777,function()
 assert(not held and packet and (pb(0)==9 or (pb(0)==5 and pb(1)==5)),'held entry')
end)
heldAt(0x7e3788,function()
 assert(packet and (pb(0)==9 or (pb(0)==5 and pb(1)==5)) and not held,'busy')
 held=packet
 record(emu.getState(),'prefix','enter')
end)
heldAt(0x7e3792,function()
 assert(held==packet,'changed head')
 record(emu.getState(),'prefix','leave')
 held=false
end)
heldAt(0x7e3796,function()
 local flag=emu.read(0x37e1,emu.memType.snesWorkRam)
 assert((held and flag==128 and packet==held) or (not held and flag==0),'wrong owner')
end)
local lo,hi,ctrl,loCount,hiCount,channel,srcBank,srcLow,srcHigh
emu.addMemoryCallback(function(a,v)
 if a==0x2115 then ctrl=v elseif a==0x2116 then lo=v else hi=v end
end,emu.callbackType.write,0x2115,0x2117)
emu.addMemoryCallback(function(a,v)
 if a==0x4301 then channel=v
 elseif a==0x4302 then srcLow=v elseif a==0x4303 then srcHigh=v
 elseif a==0x4304 then srcBank=v
 elseif a==0x4305 then loCount=v elseif a==0x4306 then hiCount=v end
end,emu.callbackType.write,0x4301,0x4306)
emu.addMemoryCallback(function(a,v)
 if held and v==1 then
  local st=emu.getState()
  local bank=emu.read(0x1034,emu.memType.snesWorkRam)
  local active=emu.read(0x1032,emu.memType.snesWorkRam)
  local dest=2*(lo+256*hi)
  local count=loCount+256*hiCount
  local source=srcLow+256*srcHigh
  assert(ctrl==128 and channel==24 and srcBank==127 and count>0 and count%2==0,'DMA type')
  assert(active~=bank and bank==dest//32768 and bank==(dest+count-1)//32768,'active VRAM')
  assert(source//32768==bank and (source+count-1)//32768==bank,'WRAM bank')
  assert(st['ppu.scanline']>=225,'active beam')
  record(st,'heldDMA',pw(8))
  record(st,'checked',pb(0)..'/'..dest..'/'..count..'/'..bank..'/'..source)
 end
end,emu.callbackType.write,0x420b,0x420b)
"""

def main(trial,mode,part):
    src=PREV/'B03'
    client=OLD if trial=='base' else ROOT/trial
    if mode in ('guard','fault'):
        if mode=='guard':from check_nes_joint1278 import main as check
        else:from fault_nes_joint1278 import main as check
        check(ROOT/part,client,src)
        return
    with patch.object(test,'BOARD',client),patch.object(test,'Timed',Meter),patch.object(test,'Bus',Queue), \
         patch.object(prev,'LUA',prev.LUA+('' if trial=='base' else CHECK)):
        for lead in (24,6):
            test.run(ROOT/f'{trial}-{mode}-{part}-{lead}',src,mode,lead,71,
                     title=part.startswith('title'),driver=profile77,version=1278)

if __name__=='__main__':main(*sys.argv[1:4])
