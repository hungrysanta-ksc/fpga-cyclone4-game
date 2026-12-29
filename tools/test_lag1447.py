# SPDX-License-Identifier: MIT
"""LAG clock skew, granted SRAM slots, lease/reader handoff and STOP checks."""
import sys
import lease_fps1414 as lease
import spi_fps1414
from prepare_lag1447 import OUT,SOURCE,DEST,WORK

def bench(phase,early,steady):
    board=DEST if early else SOURCE
    assert 'assign shadow_slot=div_cpu==2 && !corepause_active;' in (board/'rtl/nes.v').read_text()
    assert 'wire slot=shadow_slot && !battery_drive && memory_ready && !paused && !boot_hold;' in (board/'nes_live_joint.sv').read_text()
    tb=(lease.steady if steady else lease.bench)(board,phase,early,*([] if steady else [0]))
    # Supply one 3-cycle slot at divider phase 2 every twelve clocks.
    tb=tb.replace(' wire we,oe,drive,ready,fine;',""" wire we,oe,drive,ready,fine;
 bit [3:0] divcpu;
 always @(posedge clk) if(reset || divcpu==11)divcpu<=0;else divcpu<=divcpu+1;
 wire grant=divcpu==2;
 always @(negedge clk)if(!reset && (!oe || !we || drive) && (divcpu<3 || divcpu>5))
   $fatal(1,"SRAM slot overrun");""")
    tb=tb.replace(".rendering(1'b1),.capture_end(finish),",".slot(grant),")
    tb=tb.replace('addr[18:13]!=63','addr[18:13]!=58')
    tb=tb.replace('if(!ready)$fatal(1,"not ready");','while(!grant)tick();if(!ready)$fatal(1,"not ready");')
    tb=tb.replace('if(!idle || !ready)','while(!grant)tick();if(!idle || !ready)')
    tb=tb.replace('repeat(4105)tick();','repeat(12360)tick();')
    tb=tb.replace('if(lease204||!can_start||plan_closed204','if(lease204||can_start||plan_closed204')
    tb=tb.replace('#4000000','#9000000')
    return tb.replace('steady1414','lag1447').replace('axd1414','lag1447')

def run(case):
    if case=='spi':
        spi_fps1414.run('lag',family='lag',base=OUT)
        return
    assert case in ('steady','dirty')
    WORK.mkdir(parents=True,exist_ok=True)
    for phase in (1,2):
        for early in (0,1):
            label=f'{case}-{early}-{phase}'
            tb=bench(phase,early,case=='steady')
            log=lease.simulate(label,DEST if early else SOURCE,'snapshot1372_tb',tb,lease.PARTS,OUT=WORK)
            assert 'PASS lag1447' in log
            print('PASS',label,flush=True)

if __name__=='__main__':
    for case in sys.argv[1:] or ['dirty','steady','spi']:run(case)
