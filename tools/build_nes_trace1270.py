# SPDX-License-Identifier: MIT
"""Observe the first direct cancellation without changing the 65816 or game bus."""
from build_nes_launch1266 import build,Path,sys
import shutil

PROBE=""" // Passive SPI73 failure snapshot. Read the same sampled /RD and
 // address as the boot observer. Preserve the bus byte before $A413.
 reg [10:0] last_direct;
 reg cancelled;
 reg [3:0] causes;
 always @(posedge clk or posedge reset)begin
   if(reset)begin last_direct<=0;cancelled<=0;causes<=0;end
   else begin
     causes<=causes | evidence;
     if(active_sync[1] && !rd_sync[1] && wr_sync[1] && addr_stable &&
        addr_sync[23:11]==13'h014 && !cancelled)begin
       if(addr_sync[10:0]==11'h413)cancelled<=1;
       else if(!(|causes))last_direct<=addr_sync[10:0];
     end
   end
 end
 wire [15:0] fault_trace={cancelled,causes,last_direct};
"""
def stage(b):
    shutil.copytree(Path(__file__).resolve().parents[2]/"probes/nes-window1269/fit04/inputs",b)
    def edit(file,*pairs):
        p=b/(file+".sv")
        s=p.read_bytes()
        for before,after in pairs:
            assert s.count(before.encode())==1,before
            s=s.replace(before.encode(),after.encode())
        p.write_bytes(s)
    edit("nes_live_joint",("output wire out_native_spi_fault,","output wire [2:0] evidence,output wire out_native_spi_fault,"),
        (" assign out_native_spi_fault="," assign evidence={storage_fault[1],native_spi_fault,direct_fault204};\n assign out_native_spi_fault="))
    edit("fxpak_nes_screen137_top",(" wire cart_hit,cart_stop,abandon_hold;"," wire [2:0] evidence;wire cart_hit,cart_stop,abandon_hold;"),
        (".out_native_spi_fault(native_spi_fault)",".evidence(evidence),.out_native_spi_fault(native_spi_fault)"),
        ("nes_screen_status151 screen_status(","nes_screen_status151 screen_status(.evidence({abandon_hold,evidence}),"))
    edit("nes_screen_status151",("module nes_screen_status151(","module nes_screen_status151(input wire [3:0] evidence,"),
        (" reg [15:0] frames;"," reg [15:0] frames;\n"+PROBE),
        (",flags,frames,8'd3}",",flags,(cancelled || |causes) ? fault_trace : frames,8'd3}"))

if __name__=="__main__":raise SystemExit(build(Path(sys.argv[1]),stage))
