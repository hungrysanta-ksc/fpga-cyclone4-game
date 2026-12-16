# SPDX-License-Identifier: MIT
"""Use unchanged linked 1290 binaries for both isolated and combined trials."""
import sys
from unittest.mock import patch
import run_nes_joint1287 as base
from receiver_nes_joint1291 import ARM,ROOT
from trace_nes_joint1290 import WATCH

def link(name):
    return ARM/('parallel' if name in ('chain','fast') else 'runs')

def main(name,mode,part):
    if mode=='stop':
        from stop_nes_joint1290 import main as abort
        return abort(root=ROOT/name,arm=link(name),board=ROOT/name,after_map=part=='progress')
    if mode.startswith('owned'):
        return base.preclaim(ROOT/(name+part),link(name)/'front/row/literal/paced/merge/B03',
                             ROOT/name,int(mode[5:]),owned=True)
    old=base.old.prev.old
    with patch.object(base,'ROOT',ROOT),patch.object(base,'PREV',ROOT),patch.object(base,'GATE',name), \
         patch.object(old,'CHECK',old.CHECK+(WATCH if part.endswith('trace') else '')):
        base.main(name,mode,part,arm=link(name),table_gen=4)

if __name__=='__main__':main(*sys.argv[1:4])
