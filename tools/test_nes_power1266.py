# SPDX-License-Identifier: MIT
"""Probe the first native export from the unmodified Japanese game after reset."""
from test_nes_split1224 import game,bench as prior,inputs,Path,sys

def power(wd,state,rom):
    data=rom.read_bytes()[16:]
    (wd/"prg.hex").write_text(data[:262144].hex("\n"))
    (wd/"chr.hex").write_text(data[262144:].hex("\n"))

def bench(b):
    s=prior(b)
    s=s[:s.index(" integer i,start_read,len;")]+"""
 integer frames;
 reg [5:0] pixels1266[0:255];
 integer x1266;
 initial begin
   $readmemh("chr.hex",chr);$readmemh("prg.hex",prg);
   logfd=$fopen("game.txt","w");gen=1;g=1;count=0;frames=0;
   repeat(20)step();reset=0;
   while(boot)step();
   playing=1;live=1;base=cycles;
   while(cycles<14000000) begin
     step();
     if(begin_frame)frames++;
     if(owned && valid && release_request) begin
       $display("PASS1223 game RESET %d %d %d %d %d %d %d %d",cycles,frames,generation,row_count,object_count,group_count,palette_count,exception_count);
       $fclose(logfd);$finish;
     end
   end
   $fatal(1,"no export %d",frames);
 end
 always @(posedge clk) if(active) begin
   if(frame.pixels.pixel_valid)pixels1266[frame.pixels.x[7:0]]<=color;
   if(frame.row_commit && frame.row_patched) begin
     $fwrite(logfd,"X %d %d ",frame.committed_row,frame.row_slot);
     for(x1266=0;x1266<256;x1266=x1266+1)$fwrite(logfd,"%02h",pixels1266[x1266]);
     $fdisplay(logfd,"");
   end
 end
 always @(posedge clk) if(!boot && src_valid && src_ready)
   $fdisplay(logfd,"R %d %h",cycles,src_data);
endmodule
"""
    # Cold reset to the first END never owns a previous display.
    # Retain the mask check when board admission also checks waiting1273.
    joint=(b/"nes_live_joint.sv").read_text()
    if "native_display_mask[3]" in joint:
        assert "cycle!=257 || (!hold_core&&!pending_export1192&&(!cold1246||native_display_mask[3]))" in joint.replace("&&!waiting1273","")
        assert s.count(".ppu_ce(tap_ce && playing)")==1
        s=s.replace(".ppu_ce(tap_ce && playing)",".ppu_ce(tap_ce && playing && (scanline!=7 || cycle!=257 || native_display_mask[3]))")
    s=s.replace('if(frame.cart.journal.rejected)', '''if(frame.cart.journal.rejected)
     $display("GEOMETRY1266 valid=%b exception=%d palette=%d groups=%d rows=%d objects=%d fetch=%b compact=%b raster=%b patch=%b patchgen=%d gen=%d rrows=%d",valid,exception_count,palette_count,group_count,row_count,object_count,frame.fetch_valid,frame.compact_valid,frame.raster_valid,frame.patch_valid,frame.patch_generation,generation,frame.raster_rows);
   if(frame.cart.journal.rejected)''')
    s=s.replace("sample && active && !omit","sample && active")
    return (s.replace("8'h83","8'h00").replace("BOARD=3","BOARD=0")
        .replace("nes_native_frame201 frame(","nes_native_frame201 frame(.rebuilding(1'b1),.proof_valid(1'b0),.cold_commit(1'b0),")
        .replace(".warm_map(warm_map),.cancel(stop)",".warm_map(1'b0),.cancel(stop)"))

if __name__=="__main__":
    game.bootstrap=power
    game.warm=lambda wd:None
    game.SV=game.SV+["nes_native_mailbox165.sv","nes_native_export203.sv","nes_native_queue1191.sv","nes_sram1211.sv"]
    game.bench=bench
    game.physical=inputs
    import tempfile,shutil
    out,questa,source,rom=map(Path,sys.argv[1:])
    with tempfile.TemporaryDirectory() as tmp:
        b=Path(tmp)/"rtl"
        shutil.copytree(source,b)
        r=b/"nes_native_raster181.sv"
        line=" assign fine1241=line_fine;"
        r.write_text(r.read_text().replace(line,"").replace(" wire line_start=",line+"\n wire line_start="))
        game.run(out,questa,b,rom)
