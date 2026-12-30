# SPDX-License-Identifier: MIT
"""1446 board changes from the exact 1445 fitted sources."""
from pathlib import Path
import sys,shutil
from prepare_boards1311 import PROBES,edit
from prepare_cart1445 import ARM as BASE,OUT as PRIOR,GAMES,MODES,rom
OUT=PROBES/'nes-window1446'
ARM=OUT/'trial'
PREV={'gim':PRIOR/'gim/extended/fit/inputs','jbr':PRIOR/'jbr/town-fit/inputs','lag':PRIOR/'lag/fit7/inputs'}

def gain(b):
    # Both fixed-point mixers halve the APU. Recover one bit after
    # DC removal. Saturate signed peaks before the original CDC register.
    edit(b/'nes_dac162.sv', ('held_sample<=filtered;', """held_sample<=filtered[15]^filtered[14] ?
        {filtered[15],{15{~filtered[15]}}} : {filtered[14:0],1'b0};"""))

def direct_filter(b):
    # Consume the completed box sum directly on the 512th NES clock.
    # Keep all 15 input bits, the fractional DC accumulator and mailbox.
    edit(b/'nes_dac162.sv',
         (" reg [14:0] average;\n reg filter_pending;"," wire [14:0] average=sum_next[23:9];"),
         ("sum<=0;average<=0;filter_pending<=0;dc<=0;", "sum<=0;dc<=0;"),
         ("""decimation<=decimation+1'b1;filter_pending<=0;
   if(decimation==511)begin
    average<=sum_next[23:9];sum<=0;filter_pending<=1;
   end else sum<=sum_next;
   if(filter_pending)begin""","""decimation<=decimation+1'b1;
   if(decimation==511)sum<=0;else sum<=sum_next;
   if(decimation==511)begin"""))

def board(k):
    assert k in ('gim','jbr')
    dest=OUT/k/k
    shutil.copytree(PREV[k],dest,dirs_exist_ok=True)
    gain(dest)
    if k=='gim':direct_filter(dest)
    if k=='jbr':
        from jbr1446 import revise
        revise(dest)
if __name__=='__main__':
    for k in sys.argv[1:]:board(k)
