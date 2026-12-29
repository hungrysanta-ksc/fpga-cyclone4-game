# SPDX-License-Identifier: MIT
"""Generate MMC5 256 KiB patterns with two live RAM banks and full NVRAM persistence."""
from pathlib import Path
from prepare_boards1311 import edit
import shutil

ROOT=Path(__file__).resolve().parents[2]/'probes'
def build():
    path=ROOT/'nes-window1451/jbr/ram.sv'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes((ROOT/'nes-window1352/trial03/m5w/nes_checkpoint_memory.sv').read_text().encode())
    edit(path,("reg [19:0] boot;", """// Clear the 16 KiB archive, then clear the whole pattern array.
 reg [20:0] boot;"""),
         ("begin boot<=0;", "begin boot<=21'h0f0000;"),
         ("[24:14]==11'hf0","[24:15]==10'h078",2),
         ("wire [13:0] cpu_address=service_cycle ? service_address : cpumem_addr[13:0];",
          """// This profile maps $5113 banks 0 and 3 in the live core.
 // During battery and checkpoint transfer banks 1 and 2 have dedicated
 // storage in the first 16 KiB of the upper SRAM, never alias 0 or 3.
 wire archive=state_accepted && state_sel[PRG] && (state_address[14]^state_address[13]);
 reg archive_read;
 always @(posedge clk)archive_read<=archive && state_read;
 wire [13:0] cpu_address=service_cycle ? service_address : cpumem_addr[13:0];"""),
         ("(service && state_write)","(service && state_write && !archive)"),
         (".boot(boot),",".boot(boot),.archive(archive),"),
         ("{8{read_sel[PRG]}} & q[PRG]", "{8{read_sel[PRG]}} & (archive_read ? ram_q : q[PRG])"),
         ("input wire [19:0] boot,", "input wire [20:0] boot,input wire archive,"),
         ("==0 : changed;", "==0 : changed || (archive && restore);"),
         ("wire [17:0] target=clear_mem ? boot[19:2] : service ? offset : addr;",
          """wire [17:0] target=clear_mem ? (!boot[20]?{4'b0,boot[15:2]}:boot[19:2]) :
                         archive ? {4'b0,offset[13:0]} : service ? offset : addr;
 wire upper=clear_mem ? !boot[20] : archive;"""),
         ("!clear_mem && !service && !active","!clear_mem && !archive && !service && !active"),
         ("ram_addr<={1'b0,target};write_data<=clear_mem?8'd0:service?payload:value;",
          "ram_addr<={upper,target};write_data<=clear_mem?8'd0:service || archive ? payload:value;"),
         ("if(active || service)ram_addr<={1'b0,target};",
          "if(active || service || archive)ram_addr<={upper,target};"),
         ("ram_addr<={1'b1,read_addr};", """// Pages 0..15 are static following CHR upload on this layout.
       // Read them from the pattern store. Animated pages use a frozen copy.
       ram_addr<={|read_addr[17:14],read_addr};"""),
         ("else if(commit)begin\n       ram_addr", "else if(commit && |cursor[17:14])begin\n       ram_addr"))
    return path
if __name__=='__main__':print(build())
