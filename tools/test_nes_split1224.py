# SPDX-License-Identifier: MIT
"""Real T65 game frame, collector, history SRAM, queue and row misses."""
from pathlib import Path
import sys
import test_nes_game1223 as game
from test_nes_game1223 import TB

physical=game.physical
original=game.bench
init=game.bootstrap
align=False


def shifted(wd,state,rom):
    # Diagnostic only. Change the idle-loop entry phase by four CPU
    # cycles in the temporary reset stub, never patch original game PRG.
    init(wd,state,rom)
    path=wd/"prg.hex"
    image=bytearray.fromhex(path.read_text())
    i=image.index(bytes.fromhex("58 4c ec 96"),len(image)-4096,len(image)-3584)
    image[i:i+6]=bytes.fromhex("ea ea 58 4c ec 96")
    path.write_text(image.hex("\n"))


def bench(board):
    s=original(board).replace("BOARD=0",f"BOARD={8 if align else 3}")
    if align:
        s=s.replace("   playing=1;", """   playing=1;
   // Only restore the DMC timing phase once at the prior frame boundary.
   // Hardware consumes the buffer at the next put cycle.
   while(!(tap_ce && scanline==240 && cycle==0))step();
   if(console.core.apu.Dmc.dma_address!==16'heb46 || !console.core.apu.Dmc.have_buffer)
     $fatal(1,"DMC bootstrap");
   force console.core.apu.Dmc.dmc_bits=3'd7;
   force console.core.apu.Dmc.dmc_clock=1;
   #1;
   release console.core.apu.Dmc.dmc_bits;
   release console.core.apu.Dmc.dmc_clock;
""")
    s=s[:s.index(" wire hreq,hwe,ref_wait")]+" wire [31:0] ref_word;\n integer logfd;\n"+(TB/"split1224.svh").read_text()+s[s.index(" nes_native_frame201 frame"):]
    s=s.replace(" integer logfd;\n always @(posedge clk)begin\n   if(playing && console"," always @(posedge clk)begin\n   if(playing && console")
    for a,b in [
        ("wire omit=ppumem_addr==22'h2190c0 || ppumem_addr==22'h2190c1;",
         "wire omit=ppumem_addr>=22'h2190c0 && ppumem_addr<22'h2190c0+BOARD;"),
        (".release_request(owned)",".release_request(release_request)"),
        (".query(1'b0),.query_kind(3'd0),\n   .query_index(14'd0),.query_generation(16'd0)",
         """.query(query),.query_kind(query_kind),.query_index({1'b0,e_index}),
   .query_generation(query_generation),.response(hist_response),.hit(hist_hit),.data(hist_data),
   .patch_count(patch_count),.warm_map(warm_map)"""),
        (".hdone(hreq),.hrdata(history[haddr])",".hdone(hdone),.hrdata(hrdata)"),
        ('"map.hex",history','"map.hex",mem,0,8191'),
        ('   $fclose(logfd);','''   if(!pushed || pushed!=popped || !hreads || !hwrites || qreads!=qwrites ||
      !clashes1211 || qmem_fault || !warm_map)$fatal(1,"SRAM traffic %d %d %d %d %d %d %d %b",
        pushed,popped,hreads,hwrites,qreads,qwrites,clashes1211,warm_map);
   $display("SRAM1224 %d %d %d %d %d %d %d",hreads,hwrites,qreads,pushed,clashes1211,peak_h,peak_q);
   $fclose(logfd);''')]:
        assert s.count(a)==1,a
        s=s.replace(a,b)
    assert ("force console.core.apu.Dmc" in s)==align
    assert f"BOARD={8 if align else 3}" in s
    return s


def inputs(wd,b):
    physical(wd,b)
    s=(TB/"sram1211_input.svh").read_text().replace("#1.2784","#5952")
    assert "always #5952 " in s
    (wd/"sram1211_input.svh").write_text(s)
    s=(TB/"sram1211_model.svh").read_text()
    # The address must be valid through the access delay, the bus released
    # before the following writer drives. Simulation in ps, not device STA.
    s=s.replace(" assign ram_data=!soen?mem[index1211]:8'hzz;", """ wire [7:0] read_pins;
 assign #55000 read_pins=mem[index1211];
 assign ram_data=!soen?read_pins:8'hzz;
 always @(posedge clk)if((hdone || qmem_done) && !scratch_port.writing &&
   ($isunknown(ram_data) || ram_data!==mem[index1211]))$fatal(1,"late data");""")
    assert "assign #55000 read_pins" in s
    (wd/"sram1211_model.svh").write_text(s)


if __name__=="__main__":
    if "--guards" in sys.argv:
        from test_nes_refs1219 import guards
        guards(*map(Path,sys.argv[1:4]))
        sys.exit(0)
    if "--phase" in sys.argv:
        game.bootstrap=shifted
        sys.argv.remove("--phase")
    align="--align" in sys.argv
    if align:
        sys.argv.remove("--align")
    game.SV=game.SV+["nes_native_mailbox165.sv","nes_native_export203.sv","nes_native_queue1191.sv","nes_sram1211.sv"]
    game.bench=bench
    game.physical=inputs
    game.run(*map(Path,sys.argv[1:]))
