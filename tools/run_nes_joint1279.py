# SPDX-License-Identifier: MIT
"""Meter the 65816 while the linked ARM runs the normal capture schedule."""
from pathlib import Path
import sys
from unittest.mock import patch
import run_nes_joint1276 as test
from run_nes_joint1278 import Verify,Measure,profile77
from stage_nes_joint1278 import ROOT as PREV

ROOT=PREV.with_name('nes-window1279')
CLIENT=PREV/'stripe06'
LUA="""
local function mark(addr,name)
 emu.addMemoryCallback(function()
  if packet and pb(0)==10 then record(emu.getState(),'col',name) end
 end,emu.callbackType.exec,addr,addr)
end
mark(0x7e380f,'dispatch')
mark(0x7e3822,'write')
mark(0x7e384e,'compare')
mark(0x7e387b,'service')
mark(0x7e38a0,'finish')
"""

class Meter(Measure):
    def source(self,g,t):
        self.peer.ready[g]=t
        super().source(g,t)
    def frame(self,g):
        result=super().frame(g)
        result['capture_ready']=self.peer.ready.get(g+1)
        return result

class Queue(Verify):
    def __init__(self,*args):
        self.ready={}
        read=Path.read_text
        def meter(path,*args,**kwargs):
            body=read(path,*args,**kwargs)
            if path.name=='nes_joint1276.lua':
                key='local function pw(i)return pb(i)+256*pb(i+1)end'
                assert body.count(key)==1
                body=body.replace(key,key+LUA)
            return body
        with patch.object(Path,'read_text',meter):
            super().__init__(*args)

if __name__=='__main__':
    trial,mode,part=sys.argv[1:4]
    src=PREV/trial if trial=='B01' else ROOT/trial
    if mode in ('guard','fault'):
        if mode=='guard':from check_nes_joint1278 import main
        else:from fault_nes_joint1278 import main
        main(ROOT/part,CLIENT,src)
        sys.exit(0)
    with patch.object(test,'BOARD',CLIENT),patch.object(test,'Timed',Meter),patch.object(test,'Bus',Queue):
        for lead in (24,6):
            test.run(ROOT/f'{trial}-{mode}-{part}-{lead}',src,mode,lead,71,
                     title=part=='title',driver=profile77,version=1278)
