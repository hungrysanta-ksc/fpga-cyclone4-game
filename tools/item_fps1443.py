# SPDX-License-Identifier: MIT
from prepare_fps1443 import OUT
from trace_fps1443 import scenario
from test_cart1102 import run
from test_boards1338 import change

root=OUT/'diag'
def adapt(tb):
    tb=change(tb,'check_resumed_cpu(0);compare_resumed_picture(0);','check_resumed_cpu(0);wait(complete);$display("PASS pin capture");$finish;')
    tb=change(tb,'reg tracking=0;', 'reg tracking=0;integer nf=0;')
    tb=change(tb,'recording=0;complete=1;$fclose(pins_fd);',"""recording=0;delayed_ce=0;nf++;
       $display("FRAME %d",nf);$fflush();
       if(nf==3)begin complete=1;$fclose(pins_fd);end""")
    tb=change(tb,'delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
    tb=change(tb,'core.native_addr_write,pq',"1'b0,pq")
    (root/'item.sv').write_text(tb)
    return tb
if __name__=='__main__':
    rom,body,_=scenario(True)
    # Reuse the mapper-4 CHR-RAM test harness key. ROM and seed come from scenario(True).
    run('contra',OUT=root,GAMES={'contra':('diag',0)},CARTS={'diag':(0x7d,19,13,1)},
        seed=lambda _:body,rom=lambda _:rom,buttons=0,adapt=adapt,record_trace=True,pins_only=True)
