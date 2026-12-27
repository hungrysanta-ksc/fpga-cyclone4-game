# SPDX-License-Identifier: MIT
"""Exercise AXD's single external mirror, actual END and EA on two clocks."""
from prepare_fps1414 import OLD,OUT,RTL,REPO,TREE
import re
from loader_cart1102 import run as simulate

PARTS='nes_domain_reset124 nes_native_mailbox206 nes_e9_scan914 nes_plan_batch206 nes_capture_lease201 nes_chr_snapshot nes_native_export203'

def bench(board, phase, early, stale):
    live=(board/'nes_live_joint.sv').read_text()
    expr,=re.findall(r'\.retire\((\w+ && retire_permitted204)\)',live)
    assert expr.startswith('plan_closed' if early else 'retire_commit')
    tb=(REPO/'tools/snapshot_fps1372.sv').read_text()
    tb=tb.replace('RELEASE_EXPR',expr).replace('PHASE',str(phase)).replace('EARLY',str(early))
    tb=tb[:tb.index(' nes_mixed_snapshot1067')]+"""
 bit finish;
 wire [18:0] addr;
 bit [7:0] mirror[0:8191];
 wire [7:0] wbyte,receipt;
 wire we,oe,drive,ready,fine;
 wire [15:0] reply_gen;
 wire [17:0] reply_addr;
 always @(posedge clk) begin
   if(!we)begin
     if(!oe || !drive || addr[18:13]!=63)$fatal(1,"SRAM conflict");
     mirror[addr[12:0]]<=wbyte;
   end
   if(reset && (!we || !oe || drive))$fatal(1,"STOP memory");
 end
 nes_chr_snapshot snap(
   .rendering(1'b1),.capture_end(finish),.changed_group(6'd6),
   .clean_pages(receipt),.fine_receipt(fine),.ready(ready),
   .ram_q(mirror[addr[12:0]]),.ram_addr(addr),.oe_n(oe),.we_n(we),
   .drive_data(drive),.write_data(wbyte),.reply_gen(reply_gen),.reply_addr(reply_addr),
"""+tb[tb.index('   .clk(clk),.mx_192'):]
    tb=tb.replace(".mx_192(1'b0),","").replace(".fine_receipt(1'b0),.clean_pages({8{clean}})",".fine_receipt(fine),.clean_pages(receipt)")
    tb=tb.replace('q<=pattern^scan[7:0];',"q<=((scan[12:7]==6'd6) ? pattern : 8'h31)^scan[7:0];")
    tb=tb.replace("start=0;gen++;owned=1;tick();","""start=0;gen++;tick();
   if(!snap.held && @STALE@)begin
     $display("PASS reproduced stale END dropping generation %h",gen);$finish;
   end
   if(!snap.held || snap.owner!=gen)$fatal(1,"stale END dropped new lease");
   if(gen!=16'hffff && !reset && lease204 && (!fine || receipt!=6))$fatal(1,"dirty group");
   wait(snap.state==4 && !snap.dirty);repeat(8)tick();
   finish=1;tick();finish=0;owned=1;tick();
   if(!ready)$fatal(1,"not ready");""".replace('@STALE@',str(stale)))
    tb=tb.replace('if(!reply||err||data',"""if(!idle || !ready)$fatal(1,"reader busy");
   rd=1;tick();rd=0;
   if(idle || reply)$fatal(1,"reader handshake");
   repeat(3)tick();
   if(idle||reply_addr!==18'h345||reply_gen!==gen||!reply||err||data""").replace("   rd=1;tick();rd=0;\n   if(!idle", "   if(!idle")
    tb=tb.replace('if(lease204||can_start||plan_closed204','if(lease204||!can_start||plan_closed204')
    tb=tb.replace('repeat(4105)tick();','''repeat(4105)tick();
   if(@EARLY@ && (snap.dirty || mirror['h345]!=(pattern^8'h45)))$fatal(1,"repair");
   if(!@EARLY@ && !snap.dirty)$fatal(1,"baseline thawed");'''.replace('@EARLY@',str(early)))
    tb=tb.replace('#1500000','#4000000').replace('PASS export1372','PASS axd1414')
    return tb

def steady(board,phase,early):
    # Demo gameplay is dominated by captures without a CHR write.
    # After cold start the next frame must report all pages reusable.
    tb=bench(board,phase,early,0)
    for old,new in [
        ("changed=1;pattern=pattern+1'b1;tick();changed=0;", "tick();"),
        ("read_shadow(pattern-1'b1);","read_shadow(pattern);"),
        ("if(gen!=16'hffff && !reset && lease204 && (!fine || receipt!=6))",
         "if(lease204 && (fine || !clean || receipt!=8'hff))"),
        ("if(can_start||!snap.held||conflict||clean)","if(can_start||!snap.held||conflict)"),
        ('if(!0 && !snap.dirty)$fatal(1,"baseline thawed");',''),
        ('repeat(4105)tick();','repeat(2)tick();'),
        ('repeat(2)begin','repeat(5)begin'),
        ('PASS axd1414','PASS steady1414')
    ]:
        assert old in tb or (early and old.startswith('if(!0')),old
        tb=tb.replace(old,new)
    return tb

def run_steady():
    for phase in (1,2):
        for source,early in [(OLD,0),(RTL,1)]:
            board=source/TREE
            log=simulate(f'steady-{source.name}-{phase}',board,'snapshot1372_tb',
                         steady(board,phase,early),PARTS,OUT=RTL)
            assert 'PASS steady1414' in log
            print('PASS steady',source.name,phase,flush=True)

def run():
    for phase in (1,2):
        for source,early,stale in [(OLD,0,0),(OUT/'early',1,1),(RTL,1,0)]:
            board=source/TREE
            log=simulate(f'lease-{source.name}-{phase}',board,'snapshot1372_tb',
                         bench(board,phase,early,stale),PARTS,OUT=RTL)
            assert ('PASS reproduced stale END' if stale else 'PASS axd1414') in log
            print('PASS',source.name,phase,flush=True)
if __name__=='__main__':run()
