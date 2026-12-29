# SPDX-License-Identifier: MIT
"""Factor the common STOP term without changing the boot command table."""
from itertools import product
from jbr1451_board import OUT,board,patch

def generate(b):
    board(b)
    p=b/'nes_rom_loader.sv'
    old=""" wire to_idle=(from_ir && !ir_bad && (stop ||
       (phase[IDLE] && !accepted_load_begin && !accepted_start && !accepted_load_valid))) ||
  (phase[RECEIVE] && !receive_bad && stop) ||
  ((phase[SETUP] || phase[RELEASE]) && !timed_bad && stop);"""
    new=""" // On STOP, BEGIN/START/END all conflict in these five phases.
 // DATA alone is ignored on STOP. IDLE holds only without any command.
 wire idle_stop_phase=from_ir || phase[RECEIVE] || phase[SETUP] || phase[RELEASE];
 wire idle_no_control=commands_blocked || !(load_begin || start || load_end);
 wire to_idle=!fault && idle_no_control &&
   ((stop && idle_stop_phase) || (phase[IDLE] && !accepted_load_valid));"""
    if b'\r\n' in p.read_bytes():
        old,new=(s.replace('\n','\r\n') for s in (old,new))
    patch(p,(old,new))

def verify():
    for phase in range(16):
        for f,blocked,b,e,s,stop,d in product(range(2),repeat=7):
            begin,end,start,data=(v and not blocked for v in (b,e,s,d))
            ir=phase in (0,4)
            recv=phase==1
            timed=phase in (7,8)
            bad=f or end or (not blocked and ((b and (s or stop or d)) or (s and (stop or d))))
            rb=f or begin or start or (end and (stop or data))
            tb=f or begin or start or end
            old=(ir and not bad and (stop or (phase==0 and not (begin or start or data)))) or (recv and not rb and stop) or (timed and not tb and stop)
            new=not f and (blocked or not (b or s or e)) and ((stop and (ir or recv or timed)) or (phase==0 and not data))
            assert bool(old)==bool(new)
    print('PASS 2048 IDLE transitions')

if __name__=='__main__':
    verify()
    generate(OUT/'trial07/jbk')
