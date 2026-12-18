# SPDX-License-Identifier: MIT
"""Saturate the shared reader at a restored gameplay NMI. Run via FLOAT."""
from board_nes_slots1294 import OUT, ROOT, stage, once
from replay_nes_hybrid1275 import run, seed, GAMES, CARTS, rom
import sys

def abort_test():
    import loader_cart1102 as sim
    board=ROOT/'fit02/inputs'
    rtl=(board/'nes_direct206.sv').read_text()
    gate=rtl[rtl.index('reg warm1294;'):rtl.index('warm1294<=1;')+len('warm1294<=1;')]
    slot=rtl.split('.qualified_slot(',1)[1].split('),.core_safe',1)[0]
    tb="""module gate_tb;
reg nes_clk=0,nr=1,nc=0,retire_permitted=0,retire_commit=0;
reg visible1294=1,qualified_slot=1,reply=0,req=0;
always #5 nes_clk=~nes_clk;
@GATE@
wire grant,done,idle,fault;
nes_native_arbiter165 arb(.clk(nes_clk),.reset(nr),.slot(@SLOT@),.core_safe(1'b1),
 .core_request(req),.core_address(22'h1234),.fill_request(1'b1),.fill_abort(nc),
 .fill_address(22'h200000),.fill_generation(16'd1),.fill_ready(grant),.fill_response(done),
 .fill_idle(idle),.mem_ready(1'b1),.mem_response(reply),.mem_error(1'b0),
 .mem_response_address(22'h200000),.mem_data(8'h00),.fault(fault));
task tick; @(negedge nes_clk); #1; endtask
initial begin
 tick();nr=0;tick();if(grant!==0)$fatal;
 retire_commit=1;tick();if(grant!==0)$fatal;
 retire_permitted=1;req=1;tick();if(grant!==0)$fatal;
 retire_commit=0;req=0;#1;if(grant!==1)$fatal;
 tick();nc=1;tick();if(idle!==0 || warm1294!==0)$fatal;
 nc=0;reply=1;#1;if(done!==0)$fatal;
 tick();reply=0;#1;if(grant!==0 || idle!==1 || fault!==0)$fatal;
 visible1294=0;#1;if(grant!==1)$fatal;
 tick();reply=1;#1;if(done!==1)$fatal;
 tick();reply=0;visible1294=1;#1;if(grant!==0 || fault!==0)$fatal;
 $display("PASS cold, core priority, cancel in flight, drain and legacy grant");
 $finish;
end
endmodule""".replace('@GATE@',gate).replace('@SLOT@',slot)
    sim.run('abort',board,'gate_tb',tb,'nes_native_arbiter165',OUT=ROOT)
    print('PASS abort',flush=True)

def trial(label):
    scene, phase, mode = label.split('-')
    if phase not in ('1','2') or mode not in ('stock','wide'):
        raise ValueError(label)
    base = OUT/'game02'/scene
    root = ROOT/label
    root.mkdir()
    stage(root/'m4b', mode != 'stock')
    def restore(key):
        state = seed(key, OUT=base)
        if state[40] & 0x10 and state[41] & 0x20:
            state[20] &= ~8
        return state

    def adapt(t):
        if phase=='2':
            t = once(t,'always #2.976 memclk=~memclk;',
                     'initial begin #2.9;forever #2.976 memclk=~memclk;end')
        t=once(t,'.SOURCE_HOLDS_KEY(1)', '.SOURCE_HOLDS_KEY(0)')
        t=once(t,'.fill_request(1\'b0)', '.fill_request(feed1294)')
        t=once(t,'nes_native_arbiter165 #', """
integer ticks1294=0, anchors1294=0, last1294=0;
wire feed1294;
nes_native_arbiter165 #""")
        t=once(t,'reg tracking=0;',"""reg tracking=0;
assign feed1294=tracking && !pause_req && !paused && !core_reset;
always @(posedge clk)begin
 ticks1294++;
 if(tracking && core.tap_ce && core.scanline==0 && core.cycle==0)begin
   anchors1294++;
   $display("MARK1294 %d",ticks1294);
 end
 if(core_reset)fill_pending<=0;
 else if(arb.grant)begin
   if(fill_pending || !safe || core_req || !core.native_fill_slot)$fatal(1,"bad grant");
   fill_pending<=1;last1294=ticks1294;
   $display("G1294 %d %d %d",ticks1294,core.scanline,core.cycle);
 end else if(fill_reply)begin
   if(!fill_pending || fill_error || ticks1294-last1294>7 || arb.fill_response_address!==fill_key ||
      arb.fill_data!==pattern[fill_key[16:0]])$fatal(1,"bad return");
   fill_pending<=0;fill_index<=fill_index+1'b1;
   $display("R1294 %d",ticks1294);
 end
end""")
        return once(t,'wait(complete);','wait(complete && anchors1294>=2);')
    run('smb3', OUT=root, GAMES=GAMES, CARTS=CARTS, seed=restore, rom=rom,
        pins_only=True, buttons=0, record_trace=True, adapt=adapt)
    ref=(base/'smb3-pins.txt').read_bytes().splitlines()
    actual=(root/'smb3-pins.txt').read_bytes().splitlines()
    assert ref==actual and len(actual)>76000
    print('PASS',label,len(actual),flush=True)

if __name__=='__main__':
    for label in sys.argv[1:]:
        if label=='abort':
            abort_test()
        else:
            trial(label)
