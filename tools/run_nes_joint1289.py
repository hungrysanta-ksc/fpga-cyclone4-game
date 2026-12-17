# SPDX-License-Identifier: MIT
"""Run 1289 with the 1285 receiver or its deadline controls and 1287 fault injections."""
import sys
from unittest.mock import patch
import run_nes_joint1287 as base
from stage_nes_joint1289 import ROOT


old=base.old.prev.old
class Monitor(old.Clocked):
    def call(self,name,args):
        result=super().call(name,args)
        if name=='nes_runtime165_step' and self.peer.generation in (65,66,67) and self.peer.rearmed:
            v=self.symbols.get('nes_changes1278')
            if v:print('right mask',self.peer.generation,bytes(self.uc.mem_read(v,4)).hex())
        return result

if __name__=='__main__':
    if sys.argv[1] in ('quick','twin'):
        base.PREV,base.GATE=ROOT,'quick1289'
    if sys.argv[1]=='budget':
        base.PREV,base.GATE=ROOT,'budget1289'
    with patch.object(base,'ROOT',ROOT),patch.object(old,'Clocked',Monitor):
        base.main(*sys.argv[1:4])
