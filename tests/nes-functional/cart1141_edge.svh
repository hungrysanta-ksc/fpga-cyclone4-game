// Blanking $2007 demand. Recreate the last address and strobe window,
// including normal ALE and a late request after the address phase.
reg [8:0] edge_dot;
reg [4:0] edge_read;
reg cpu_issue;
reg [24:0] cpu_key;
bit fixed_board;
int context_hits, fast, held, rejected, stops;
localparam [63:0] hardware_context=64'he301405dc4202ee2;
task automatic edge_case(input int change, input int contender, input int kind);
    int cycles, waits, grants, replies;
    bit sampled, match_context;
    logic [21:0] want;
    @(negedge clk);
    reset=1; edge_dot=228; cpu_issue=0; cpu_key='h301;
    edge_read=0;
    want=22'h202ee2;
    repeat(12) @(negedge clk);
    // The physical fault was in active play, after both reset synchronizers
    // had released. Start the sweep on an idle, already running ROM port.
    force core.core.game147_prefetch_hint=0;
    reset=0; repeat(14) @(negedge clk);
    if(!core_ready || service.busy || service_fault)$fatal(1,"reader warm-up");
    // The STOP word also records a CPU cache hit. Prime a separate
    // PRG line through the real reader before testing the CHR deadline.
    cpu_key='h307;cpu_issue=1;
    @(negedge clk);cpu_issue=0;repeat(13)@(negedge clk);
    if(!cpu_valid || service.busy || service_fault)$fatal(1,"CPU hit missing");
    cpu_key='h301;
    release core.core.game147_prefetch_hint;
    // A PRG grant already in progress when the PPUDATA read begins.
    if(contender==-2)begin
        cpu_issue=1; #1;
        if(!core_req || core_key!==22'h301)$fatal(1,"missing CPU grant");
        @(negedge clk);
        cpu_issue=0;
    end
    core.core.div_ppu=1;
    core.core.div_cpu=(kind==4)?5:(kind==6)?9:1;
    edge_dot=(kind==4)?311:310;
    edge_read=(change<0)?4:0;
    cycles=0; waits=0; grants=0; replies=0; sampled=0; match_context=0;
    // kind 2 withholds all grants. An expired wait must still raise error 2.
    if(kind==2 || kind==7)force mem_ready=0;
    // Corrupt only bit 17, in the CHR offset. The full reply tag must still fail.
    if(kind==5)force reply_key=22'h222ee2;
    while(!sampled && cycles<32)begin
        if(kind==7 && cycles==5)release mem_ready;
        if(cycles==change)edge_read=16;
        cpu_issue=cycles==contender;
        if(!cpu_issue)cpu_key='h307;else cpu_key='h301;
        #1;
        if(core_req && core_key==(want & ~22'h8))grants++;
        if(core_reply && reply_key==(want & ~22'h8))replies++;
        if(kind==0 && ((change==-1 && contender<=0)||(change==3 && contender==-1)) &&
           (core_req || core_reply))
            $display("BUS change=%0d contender=%0d tick=%0d grant=%b key=%h reply=%b tag=%h",
                     change,contender,cycles,core_req,core_key,core_reply,reply_key);
        if(core.core.sprite_wait)begin
            if(ce || core.core.cpu_ce || core.core.cart_ce || edge_dot!=((kind==4)?313:312))
                $fatal(1,"hold overlaps consuming edge");
            waits++;
            if(kind==3)begin
                @(negedge clk); reset=1; repeat(15) @(negedge clk);
                if(service_fault || arb_fault || service.busy || core.core.wait_rom.waited)
                    $fatal(1,"STOP left a pending transfer");
                stops++;return;
            end
        end
        if(ce && edge_dot==((kind==4)?313:312))begin
            sampled=1;
            if(pa!==want || !pr || core.rom_cpu_sample!==0) $fatal(1,"sample identity %h expected %h, read=%b",pa,want,pr);
            if(service.fault_trigger)
                $display("SNAP %016h %016h",service.fault_context,core.ppu_fault_state154);
            if(service.fault_context===hardware_context && service.fault_trigger)begin
                if(core.ppu_fault_state154!==64'h7bce12003b8b8bfc)
                    $fatal(1,"unexpected PPU context %h",core.ppu_fault_state154);
                match_context=1;context_hits++;
            end
            if(fixed_board && kind!=2 && kind!=5 && ppu_valid!==1)$fatal(1,"no validated response");
            if(ppu_valid && ppu_rom_data!==pattern[want[17:0]])$fatal(1,"wrong CHR byte");
        end
        begin
            bit advance;
            advance=ce;
            @(negedge clk);
            if(advance)begin edge_dot++;if(change<0)edge_read=edge_read<<1;end
        end
        cycles++;
    end
    if(kind==2)release mem_ready;
    if(kind==5)release reply_key;
    if(!sampled || arb_fault)$fatal(1,"missing sample or arbiter error");
    if(kind==2 || kind==5)begin
        if(!service_fault || code!=((kind==2)?2:4) || (fixed_board && waits!=15))
            $fatal(1,"independent check/timeout %d code=%d",waits,code);
        rejected++;
    end else if(fixed_board)begin
        if(service_fault || grants!=1 || replies!=1)$fatal(1,"bad resolved read %d %d %d",code,grants,replies);
        if(waits)held++;else fast++;
    end
    $display("DATA_EDGE change=%0d contender=%0d kind=%0d sample=%0d wait=%0d fault=%0d same=%0d",
             change,contender,kind,cycles,waits,service_fault,match_context);
endtask
initial begin
    fixed_board=$test$plusargs("fixed");
    fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=131072)$fatal;
    fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
    force core_reset=reset;
    force core.core.reset_noSS=reset;
    force core.core.corepause_active=0;force core.core.freeze_clocks=0;
    force core.core.skip_ppu_cycle=0;force core.core.mr_int=0;force core.core.mw_int=0;
    force core.core.cpumem_addr=cpu_key;force core.core.cpumem_read=cpu_issue;
    force core.core.rom_cpu_address_valid=cpu_issue;
    force core.core.rom_cpu_sample=0;force sleeping=0;
    force core.core.multi_mapper.c1=7'h05;
    force core.core.ppu.scanline=247;force core.core.ppu.cycle=edge_dot;
    force core.core.ppu.vram=15'h0ee2;
    force core.core.ppu.vram_a_byte=8'he2;force core.core.ppu.vram_pins=8'hff;
    force core.core.ppu.bg_patt1=0;force core.core.ppu.is_rendering_d=0;
    force core.core.ppu.is_rendering=0;force core.core.ppu.re_sr=0;
    force core.core.ppu.sprite_load_en=1;
    force core.core.ppu.read_2007_delayed=edge_read;
    force core.core.ppu.write_2007_delayed=0;
    for(int c=8;c<=10;c++)
        for(int contender=-2;contender<=3;contender++)edge_case(c,contender,0);
    edge_case(-1,-1,0);
    edge_case(-1,-1,4);
    edge_case(-1,-1,7);
    edge_case(8,-1,6);
    edge_case(8,-1,2);
    edge_case(-1,-1,5);
    if(fixed_board)edge_case(8,-1,3);
    if(!fixed_board && context_hits==0)$fatal(1,"no match for hardware STOP");
    if(fixed_board && (!held || !fast || !stops || context_hits))$fatal(1,"coverage");
    $display("PASS PPUDATA deadline matrix context_hits=%0d fast=%0d held=%0d rejected=%0d stops=%0d",
             context_hits,fast,held,rejected,stops);$finish;
end
