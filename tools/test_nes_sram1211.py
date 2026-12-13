# SPDX-License-Identifier: MIT
"""Use 1207 capture/STOP tests with the 1211 board's SRAM pins and queue."""
from pathlib import Path
import argparse
import shutil
import tempfile
from measure_nes_aperture1164 import run_process
from test_nes_window1207 import TB, P, MODULES


def bench(wd):
    for name in ("side1210_check","window1207_bus","window1208_checks","sram1211_input","sram1211_model"):
        shutil.copy(TB/(name+".svh"),wd)
    old=(TB/"geometry230_tb.sv").read_text()
    top=old[:old.index(" wire query,response")]+old[old.index(" wire [63:0] data;"):old.index(" wire exporter_release")]
    top+=' reg [106:0] stimulus[0:233*341-1];reg [191:0] palfile[0:0];\n'
    src=(TB/"window1207_capture.svh").read_text()
    src=src.replace(" wire query,release_request;",'`include "sram1211_input.svh"\n wire query,release_request;')
    src=src.replace(".tx_valid(),.tx_ready(1'b1),.tx_data()",".tx_valid(src_valid),.tx_ready(src_ready),.tx_data(src_data)")
    start=src.index("       pair_value=")
    end=src.index("           $fatal(1,\"bank contents",start)
    src=src[:start]+"""       physical=((i&32)<<5)|((i>>6)<<5)|(i&31);
       for(b=0;b<2;b++)begin
         expanded=(i/64 >= (b==g[0]?frame.cart.journal.compact.rows.extent:
                              frame.cart.journal.compact.rows.older)) ? 0 :
                  {mem[b*4096+i*2+1],mem[b*4096+i*2]};
         base=(g-905-(b!=g[0]))*4096+physical*2;
         if(expanded!==(base<0?16'd0:{pages[base+1],pages[base]}))
"""+src[end:]
    src=src.replace("   $display(\"PASS1207 capture", """   wait(popped==pushed);repeat(20)cycle();
   if(qmem_fault || !clashes1211 || qwrites!=qreads)$fatal(1,"input");
   $display("PASS1211 SRAM %0d %0d %0d %0d %0d %0d %0d %0d",hreads,hwrites,qreads,pushed,
     peak_records,clashes1211,peak_h,peak_q);
   $display("PASS1207 capture""")
    # Actual capture cadence, including the gap after each ACK.
    src=src.replace(" integer journal,", " integer epoch;\n integer journal,")
    src=src.replace("     `ifdef TRANSCRIPT\n     if(f==907)epoch", "     `ifdef SRAM1211\n     if(f==907)epoch")
    src=src.replace("     `ifdef TRANSCRIPT\n     if(f>907)while", "     `ifdef SRAM1211\n     if(f>907)while")
    src=src.replace("   if(export_error)", """   if(owned && ticks-origin>340983)
     $fatal(1,"late source %d tx=%d count=%d wr=%d rd=%d pending=%b ready=%b running=%b",
       f,exporter.state,pushed,qwrites,qreads,frame.arbiter.pending,frame.cart.source_free,frame.cart.journal.running);
   if(export_error)""")
    (wd/"driver.sv").write_text(top+src)
    guard=(TB/"window1207_guard_tb.sv").read_text()
    guard=guard.replace(" `ifdef ROWS1208", """ wire stop1211=stop;
 wire qmem_req=0,qmem_we=0;
 wire [12:0] qmem_addr=0;
 wire [7:0] qmem_wdata=0;
 `include "sram1211_model.svh"
 `ifdef ROWS1208""",1).replace("repeat(1500)","repeat(3000)")
    # The shared pin model replaces the old standalone queue pin test.
    extra=(TB/"window1208_checks.svh").read_text()
    extra=extra[extra.index(" task automatic extra_checks"):extra.index("     for(k=0;k<4;k++)begin\n       qa=")]
    extra+='     $display("PASS1211 rows");\n   end\n endtask\n'
    (wd/"window1208_checks.svh").write_text(extra)
    guard=guard.replace('   $display("PASS1207 guards");', '''   // Corrupt a committed byte after the forward scan. Hiding the last
   // change from the independent reverse scan must prevent publication.
   begin_page(4);wait(dut.check_map.backwards);cycle();
   if(mem[0]!==8'ha7)$fatal(1,"no target history");
   mem[0]=8'ha9;
   wait(fault);cycle();
   if(!active || retired)$fatal(1,"lost change");
   cancel();
   // STOP between setup and the final write acknowledgment. Neither
   // bank is eligible for a sparse update after this interruption.
   begin_page(2);wait(!swen);cycle();stop=1;#1;
   if(!swen || hdone || !soen)$fatal(1,"live pins");
   cancel();
   begin_page(2);consume_all(906);finished=0;
   begin_page(1);consume_all(905);finished=0;
   if(!active || busy || fault || dut.check_map.usable!=3)$fatal(1,"SRAM reseed");
   $display("PASS1211 corrupt history, STOP write and two reseeds");
   $display("PASS1207 guards");''')
    (wd/"window1207_guard_tb.sv").write_text(guard)


def simulate(out,questa,board,guards,augment=None):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="queue1211-") as tmp:
        wd=Path(tmp)
        def sim(exe,args,name):
            return run_process(questa/(exe+".exe"),args,wd,out/(name+".log"),1800)
        bench(wd)
        shutil.copy(P/"nes-stream1206/rtl01/pages.bin",wd)
        for pat in ("frame*.hex","frame*.palette"):
            for src in (P/"nes-geometry230/rtl02").glob(pat):
                shutil.copy(src,wd)
        modules=MODULES+["nes_side1210","nes_obj1209","nes_history1211","nes_sram1211",
          "nes_native_queue1191","nes_native_mailbox165","nes_native_export203",
          "nes_native_frame201","nes_native_planes165","nes_patch_capture181",
          "nes_patch_rows181","nes_native_compact181","nes_native_raster181"]
        sources=[m+".sv" for m in modules]
        for filename in sources:
            shutil.copy(board/filename,wd)
        raster=wd/"nes_native_raster181.sv"
        code=raster.read_text()
        line=" assign column1187={line_v[10],line_v[4:0]};"
        raster.write_text(code.replace(line,"").replace(" wire line_start=",line+"\n wire line_start="))
        shutil.copy(TB/"queue1211_tb.sv",wd)
        sources.append("queue1211_tb.sv")
        if augment:
            augment(wd,sources)
        sim("vlib",["work"],"library")
        opts=["+define+"+name for name in ("ROWS1208","OBJ1209","EXPORT1209","SLOTS1210","SRAM1211")]
        sim("vlog",["-sv",*opts,*sources,"driver.sv","window1207_guard_tb.sv"],"compile")
        log=sim("vsim",["-c","window1207_guard_tb","-do","run -all; quit -f"],"guards")
        assert "PASS1207 guards" in log and "PASS1211 rows" in log and "PASS1211 corrupt history" in log
        if guards:
            log=sim("vsim",["-c","queue1211_tb","-do","run -all; quit -f"],"stall")
            assert "PASS1211 stall 401 records 4812 bytes" in log
            return
        log=sim("vsim",["-c","geometry230_tb","-do","run -all; quit -f"],"capture")
        assert "PASS1207 capture" in log and "PASS1211 SRAM" in log
        shutil.copy(wd/"collected.txt",out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("out","questa","board"):
        p.add_argument(name,type=Path)
    p.add_argument("--guards",action="store_true")
    args=p.parse_args()
    simulate(args.out,args.questa,args.board,args.guards)
