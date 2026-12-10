// Passive trace at the actual ROM service boundary. No change to sample checks.
reg [95:0] recent [0:15];
integer cursor=0, ticks=0, other_waits=0;
always @(posedge clk) begin
 ticks++;
 recent[cursor]={core.core.ppu.scanline,core.core.ppu.cycle,core.core.div_ppu,
                 core.core.div_cpu,pa,core.game148_hint_physical,core_key,
                 ce,pr,ppu_valid,core_req,core_reply,core.core.sprite_wait};
 cursor=(cursor+1)&15;
 if(core.core.sprite_wait && core.core.wait_eligible &&
    !(core.core.sprite_preview699 && !core.core.cycle[0]))other_waits++;
 if(ticks%400000==0 || (paused && load_req))begin
   $display("TRACE ticks=%d paused=%b idle=%b sleep=%b load=%d cpu=%h line=%d dot=%d stalls=%d",ticks,
    paused,rom_idle,sleeping,loads,ca,core.core.ppu.scanline,core.core.ppu.cycle,other_waits);
   $fflush();
 end
 if(!core_reset && !boot_hold && !paused && !sleeping &&
    core_req!==1'b0 && $isunknown(core_key))
   $fatal(1,"unknown request %h PPU=%h CPU=%h",core_key,pa,ca);
end
task automatic bad_chr;
 for(integer i=0;i<16;i++)$display("ROM %h",recent[(cursor+i)&15]);
 $fatal(1,"CHR mismatch %h valid=%b data=%h expected=%h",pa,ppu_valid,ppu_rom_data,pattern[pa[$clog2($size(pattern))-1:0]]);
endtask
