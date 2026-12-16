# SPDX-License-Identifier: MIT
"""Run 1288 with the 1285 receiver or its deadline controls and 1287 fault injections."""
import sys
from unittest.mock import patch
import run_nes_joint1287 as base
from stage_nes_joint1288 import ROOT
from receiver_nes_joint1288 import LIMIT, SAFE

old=base.old.prev.old
class Monitor(old.Clocked):
    def call(self,name,args):
        result=super().call(name,args)
        if name=='nes_runtime165_step' and self.peer.generation in (65,66,67) and self.peer.rearmed:
            v=self.symbols.get('nes_changes1278')
            if v:print('right mask',self.peer.generation,bytes(self.uc.mem_read(v,4)).hex())
        return result

if __name__=='__main__':
    if sys.argv[1]=="tail":base.PREV,base.GATE=ROOT,LIMIT
    if sys.argv[1]=='beam':base.PREV,base.GATE=ROOT,SAFE
    with patch.object(base,'ROOT',ROOT),patch.object(old,'Clocked',Monitor):
        if sys.argv[2]=='queued' and sys.argv[1]=='beam':
            # At lead 6 two more tile packets separate op9 and SEAL in g44.
            test=old.test
            run=test.run
            def first(path,link,m,lead,*args,**kw):
                assert lead==6
                return run(path,link,m,24,*args,**kw)
            with patch.object(test,'run',first):
                base.main(*sys.argv[1:4])
        elif sys.argv[2]=='early':
            test=old.test
            run=test.run
            def second(path,link,m,lead,*args,**kw):
                assert lead==24
                return run(path,link,m,6,*args,**kw)
            with patch.object(test,'run',second):
                base.main(sys.argv[1],'head5',sys.argv[3])
        else:
            base.main(*sys.argv[1:4])
