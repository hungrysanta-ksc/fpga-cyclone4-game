// Compare every walked byte against a separate linear image. Cancel in upper CHR.
module walker1160;
 localparam WORDS=@WORDS@, PAIR=@PAIR@;
 bit clk,reset=1,save,load,wr,rd;
 always #5 clk=!clk;
 wire [25:0] a;
 wire [63:0] d,din,back,regout;
 wire [9:0] r;
 wire [24:0] addr;
 wire [2:0] region;
 wire [7:0] wdata;
 wire saving,loading,busy,req,rnw,done,rwe,memwr;
 reg [63:0] data[0:WORDS-1];
 bit ack;
 int count,pat,work,abort_count;
 wire memrd,init_done,oe,we,en;
 bit verify;
 wire [18:0] ext;
 wire [7:0] value_out,memq;
 reg [7:0] sram[0:524287];
 wire [7:0] qmem,ex_q,prg_q;
 wire ex_driven;
 assign qmem=en?value_out:8'hzz;
 assign #2 qmem=oe?8'hzz:sram[ext];
 always @(negedge clk)if(!we)begin
   if(!oe || !en || ext[18])$fatal(1,"write control");
   sram[ext]=qmem;
 end
 nes_checkpoint_memory mem(.clk(clk),.reset(reset),.paused(1'b1),
  .ppumem_read(1'b0),.ppumem_write(1'b0),.cpumem_write(1'b0),.slot(1'b0),
  .request(1'b0),.held(1'b0),.ram_addr(ext),.ram_q(qmem),.oe_n(oe),.we_n(we),
  .drive_data(en),.write_data(value_out),.init_done(init_done),
  .state_address(addr),.state_read(memrd),.state_write(memwr),.state_wdata(wdata),.state_rdata(memq));
 wire [15:0] idx=a[16:1];
 wire [7:0] value=addr[7:0]^addr[15:8]^{addr[17:16],region,3'd3};
 assign back=data[idx];
 savestates w(.clk(clk),.reset_in(reset),.save(save),.load(load),.paused(1'b1),
  .savestate_address(32'd58720256),.increaseSSHeaderCount(1'b0),.load_done(done),
  .sleep_savestate(busy),.saving_savestate(saving),.loading_savestate(loading),
  .BUS_Din(din),.BUS_Dout(regout),.BUS_Adr(r),.BUS_wren(rwe),
  .Save_RAMType(region),.Save_RAMAddr(addr),.Save_RAMWrEn(memwr),
  .Save_RAMRdEn(memrd),
  .Save_RAMReadData(region==1 ? ex_q : verify && (region==2 || region==5) ? memq : value),.Save_RAMWriteData(wdata),
  .bus_out_Adr(a),.bus_out_ena(req),.bus_out_rnw(rnw),.bus_out_Din(d),
  .bus_out_Dout(back),.bus_out_done(ack));
 reg [15:0] ca;
 reg [13:0] pa;
 reg [7:0] val;
 wire [24:0] cpu;
 wire [21:0] ppu;
 cart_top cart(.clk(clk),.ce(1'b1),.paused(busy),.reset(reset),.prg_ain(ca),.prg_write(wr),
  .prg_read(rd),.prg_din(val),.prg_aout(cpu),.chr_ain_orig(pa),.chr_aout(ppu),
  .render(1'b0),.SaveStateBus_Adr(r),.SaveStateBus_Dout(regout),.SaveStateBus_load(loading),
  .SaveStateBus_wren(rwe),.SaveStateBus_Din(din),.Savestate_MAPRAMactive(busy),.Savestate_MAPRAMAddr(addr[12:0]),
  .Savestate_MAPRAMWrEn(memwr && region==1),.Savestate_MAPRAMWriteData(wdata),
  .Savestate_MAPRAMReadData(ex_q),.prg_bus_write(ex_driven),.prg_dout(prg_q));
 always @(posedge clk)begin
  ack<=req && !reset;
  if(reset)begin count=0;pat=0;work=0;end
  else begin
   if(req)begin
    if(a!==58720256+2*(rnw?count:(count+1)%WORDS))$fatal(1,"stream %d %h",count,a);
    if(!rnw && verify)begin
      if((idx>=97 && idx<32993 || idx>=33505) && d!==data[idx])
       $fatal(1,"physical readback %d %h expected %h",idx,d,data[idx]);
    end else if(!rnw)data[idx]=d;
    count++;
   end
   if(memwr && (region==2||region==5))begin
    if(wdata!==value)$fatal(1,"payload %h",addr);
    if(region==2)begin if(addr!==25'h200000+pat)$fatal(1,"pat %h %d",addr,pat);pat++;end
    else begin if(addr!==25'h3c0000+work)$fatal(1,"work %h %d",addr,work);work++;end
   end
  end
 end
 task automatic put(input int x,v);
  @(negedge clk);ca=x;val=v;wr=1;@(negedge clk);wr=0;
 endtask
 task automatic mapped;
  for(int i=0;i<8;i++)begin
   pa=i*1024+777;#1;if(ppu!==22'h200000+(255-i*31)*1024+777)$fatal(1,"page %d %h",i,ppu);
  end
  for(int i=0;i<4;i++)begin
   int page;
   ca=32768+i*8192+100;page=PAIR?(i<2?96+i:124+i):94+i*2;#1;
   if(cpu!==page*8192+100)$fatal(1,"PRG %d %h",i,cpu);
  end
  ca=16'h6000;#1;if(cpu!==(PAIR?25'h3c2000:25'h3c0000))$fatal(1,"work bank");
 endtask
 task automatic start_load;
  reset=1;repeat(5)@(negedge clk);reset=0;wait(init_done);@(negedge clk);load=1;@(negedge clk);load=0;
 endtask
 initial begin
  repeat(6)@(negedge clk);reset=0;
  for(int i=0;i<8;i++)put('h5120+i,255-i*31);
  for(int i=0;i<4;i++)put('h5114+i,128+94+i*2);
  if(PAIR)put('h5117,127);
  put('h5113,1);mapped();
  for(int j=0;j<1024;j++)put('h5c00+j,j^(j>>4));
  @(negedge clk);save=1;@(negedge clk);save=0;wait(busy);wait(!busy);
  if(count!=WORDS || data[0][63:32]!==2*WORDS)$fatal(1,"size %h %d",data[0],count);
  for(int j=0;j<1024;j++)begin
   if(data[97+j/8][8*(j%8)+:8]!==8'(j^(j>>4)))$fatal(1,"ExRAM save %d",j);
   put('h5c00+j,~(j^(j>>4)));
  end
  start_load();wait(pat==200000);@(negedge clk);start_load();
  wait(done);@(negedge clk);
  if(count!=WORDS || pat!=262144 || work!=(PAIR?16384:8192))$fatal(1,"coverage %d %d %d",count,pat,work);
  mapped();
  wait(!busy);rd=1;
  for(int j=0;j<1024;j++)begin
   @(negedge clk);ca='h5c00+j;@(posedge clk);#1;
   if(!ex_driven || prg_q!==8'(j^(j>>4)))$fatal(1,"ExRAM read %d",j);
  end
  rd=0;
  verify=1;wait(!busy);@(negedge clk);count=0;save=1;@(negedge clk);save=0;wait(busy);wait(!busy);
  if(count!=WORDS)$fatal(1,"incomplete readback");
  $display("PASS physical readback, full walker %d words, CHR=%d WRAM=%d ExRAM=1024, interrupted reload and banks",count,pat,work);
  $finish;
 end
 initial begin repeat(18000000)@(posedge clk);$fatal(1,"walker timeout %d",count);end
endmodule
