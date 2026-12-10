task automatic load_file;
  foreach(loaded_word[i]) loaded_word[i]=0;
  loads=0;
  @(negedge clk);load_req=1;@(negedge clk);load_req=0;
  wait(restored);wait(!sleeping);wait(paused);@(negedge clk);
  if(loads!=WORDS)$fatal(1,"incomplete slot %d",loads);
endtask
task automatic cold_pause;
  @(negedge clk);reset=1;pause_req=0;repeat(10)@(negedge clk);reset=0;
  wait(init_done);pause_req=1;wait(paused);@(negedge clk);
endtask
task automatic picture_from_file;
  integer f;
  pause_req=0;wait(!paused);compare_resumed_picture(0);
  f=$fopen("slot.pic","wb"); if(!f)$fatal;
  foreach(reference_pixels[i])$fwrite(f,"%c",{2'b00, reference_pixels[i]});
  $fclose(f);
endtask
integer captured=0;
reg [63:0] first_value[0:63];
// For ordinary register words the old checkpoint sampled the complete live
// bus once. Compare the serialized result with that independent reference.
always @(negedge clk) if(core.core.saving_savestate && captured<64 &&
    core.core.SaveStateBus_Adr==captured) begin
  first_value[captured]=core.core.SaveStateBus_Dout;
  captured++;
end
reg [95:0] live_banks;
reg [63:0] live_config;
wire [63:0] current_banks=core.core.multi_mapper.cartridge.regs;
wire [31:0] current_config=core.core.multi_mapper.extension.saved_config;
initial begin
  fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
  fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
  $readmemh("user.hex",checkpoint);
  repeat(8)@(negedge clk);cold_pause();load_file();
  $display("SLOT after load PRG=%h config=%h",current_banks,current_config);
  if(@OLD@)begin
    if(current_banks===checkpoint[33] || current_config===checkpoint[35][63:32])
      $fatal(1,"baseline unexpectedly restored mapper");
    picture_from_file();
  end else begin
    if(current_banks!==checkpoint[33] || current_config!==checkpoint[35][63:32])
      $fatal(1,"mapper restore");
    for(int i=0;i<12;i++)
      if(core.core.multi_mapper.extension.chr_bank[i]!==checkpoint[34+i/8][8*(i%8)+:8])
        $fatal(1,"CHR load lane %d",i);
    for(int i=0;i<1024;i++)
      if(core.core.multi_mapper.extension.exram[i]!==checkpoint[97+i/8][8*(i%8)+:8])
        $fatal(1,"ExRAM load %d",i);
    picture_from_file();
    @(negedge clk);pause_req=1;wait(paused);@(negedge clk);
    // Independent values in all 12 banks prevent a mirrored state word passing.
    for(int i=0;i<12;i++)begin
      core.core.multi_mapper.extension.chr_bank[i]=8'(13*i+29);
      live_banks[8*i+:8]=core.core.multi_mapper.extension.chr_bank[i];
    end
    live_config={current_config,32'b0};saves=0;
    save_req=1;@(negedge clk);save_req=0;wait(sleeping);wait(!sleeping);
    if(captured!=64)$fatal(1,"register capture coverage");
    for(int i=1;i<=64;i++)if(!(i inside {[8:11],[33:36]}) &&
        checkpoint[i]!==first_value[i-1])$fatal(1,"register capture word %0d",i);
    if(saves!=WORDS || checkpoint[34]!==live_banks[63:0] ||
       checkpoint[35]!=={live_config[63:32],live_banks[95:64]})$fatal(1,"CHR save");
    @(negedge clk);pause_req=0;wait(!paused);compare_resumed_picture(0);
    cold_pause();load_file();pause_req=0;wait(!paused);compare_resumed_picture(1);
  end
  $display("PASS Voyage physical slot old=%0d words=%0d",@OLD@,loads);$finish;
end
initial begin repeat(9000000)@(posedge clk);$fatal(1,"timeout words=%0d",loads);end
