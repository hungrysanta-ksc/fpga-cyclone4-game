# SPDX-License-Identifier: MIT
"""Factor the loader count enable and predecode the two eligible state sets."""
from play_fps1470 import OUT
from shutil import copytree
from prepare_boards1311 import edit
from itertools import product
import sys


def verify():
    tests=0
    for phase in range(9):
        for reset, fault, b, end, start, stop, valid, preset, terminal in product(range(2),repeat=9):
            clear=stop and not (b or end or start) and phase in (0,4,1,7,8)
            begin=b and not (end or start or stop or valid) and phase in (0,4)
            advance=phase==8 and terminal and not (stop or b or end or start)
            old=reset or (not fault and (clear or begin or advance))
            request=(not stop and not valid and phase in (0,4)) if b else (
                    phase in (0,4,1,7,8) if stop else (phase==8 and terminal))
            new=reset or (not (fault or end or start) and request)
            assert bool(new)==bool(old)
            if new and not reset:
                assert bool(begin and preset)==bool(b and preset)
            tests+=1
    return tests


def apply(src, dst):
    copytree(src,dst)
    f=dst/'nes_rom_loader.sv'
    t=f.read_text()
    assert 'to_release,to_setup,to_failed,to_run,to_ready,to_hold,to_write,to_receive,to_idle' in t
    assert 'if(reset)phase<=16\'b1;' in t and 'else if(active_reset)phase<=16\'b1;' in t
    assert 'IDLE=0,RECEIVE=1,WRITE=2,HOLD=3,READY=4,RUN=5,FAILED=6,SETUP=7,RELEASE=8' in t
    old=t[t.index(' wire count_stop='):t.index(' wire count_increment_data=')]
    assert 'active_reset || (!fault && (count_stop || count_begin || count_advance))' in old
    edit(f,(old,""" // Mirror the two count-eligible state sets at the same edge as phase.
 reg begin_room1470,stop_room1470;
 always @(posedge mem_clk or posedge reset)begin
  if(reset)begin begin_room1470<=1;stop_room1470<=1;end
  else if(active_reset)begin begin_room1470<=1;stop_room1470<=1;end
  else begin
   begin_room1470<=to_idle || to_ready;
   stop_room1470<=to_idle || to_ready || to_receive || to_setup || to_release;
  end
 end
 wire request1470=accepted_load_begin ? (begin_room1470 && !stop && !accepted_load_valid) :
                  stop ? stop_room1470 : (phase[RELEASE] && terminal);
 wire count_update=active_reset || (!fault && !accepted_load_end && !accepted_start && request1470);
"""),('count_begin && load_chr32 && !active_reset','accepted_load_begin && load_chr32 && !active_reset',2))
    assert 'count_begin' not in f.read_text()


if __name__=='__main__':
    print(verify())
    for k in sys.argv[1:]:
        apply(OUT/k/'fit/inputs',OUT/'count'/k)
