module sx16_pins1090_tb;
 reg clk=0,reset=1,wr=0;
 reg [15:0] addr=0;
 reg [13:0] ppu=0;
 reg [7:0] data=0;
 wire [25:0] state_out;
 wire [17:0] inner;
 wire [18:0] prg;
 wire [14:0] battery;
 wire [13:0] chr,preview;
 wire enabled;
 nes_mmc1_1063 dut(.clk(clk),.reset(reset),.cpu_ce(1'b1),.cpu_write(wr),.preview_write(wr),
  .cpu_address(addr),.cpu_data(data),.ppu_address(ppu),.lookahead(ppu),
  .restore(1'b0),.restored_state(26'd0),.saved_state(state_out),.prg_address(inner),
  .ram_selected(enabled),.chr_address(chr),.predicted_chr(preview));
 nes_sxrom_address1065 pins(state_out[4],ppu[12],state_out[9:5],state_out[14:10],inner,addr[12:0],prg,battery);
 task tick; #2;clk=1;#2;clk=0;#1;endtask
 task serial(input int a,v);
  reg [13:0] predicted;
  for(int i=0;i<5;i++)begin
   wr=0;tick();addr=a;data=v>>i;wr=1;#1;predicted=preview;tick();
   if(i==4 && chr!==predicted)$fatal(1,"fifth write %h != %h",predicted,chr);
  end
 endtask
 int kind,address,value,stamp,last=-10,fd,roms=0,rams=0,patterns=0,writes=0;
 initial begin
  tick();reset=0;
  fd=$fopen("trace.txt","r");if(!fd)$fatal;
  while($fscanf(fd,"%h %h %h %h",kind,address,value,stamp)==4)case(kind)
   0:begin
    if(stamp<=last)$fatal;
    if(stamp!=last+1)begin wr=0;tick();end
    addr=address;data=value;wr=1;tick();last=stamp;writes++;
   end
   1:begin addr=address;ppu=0;#1;if(prg!==value)$fatal(1,"PRG frame %d %h != %h",stamp,prg,value);roms++;end
   3:begin ppu=address;#1;if(chr!==value)$fatal(1,"CHR frame %d %h != %h",stamp,chr,value);patterns++;end
   4:begin addr=address;ppu=0;#1;if(!enabled || battery!==value)$fatal(1,"battery frame %d %h != %h",stamp,battery,value);rams++;end
   default:$fatal;
  endcase
  if(roms!=14400 || patterns!=28800 || rams!=3600 || writes!=53571)$fatal;
  for(int mode=0;mode<2;mode++)for(int a=0;a<32;a++)for(int b=0;b<32;b++)begin
   serial('h8000,12+mode*16);serial('ha000,a);serial('hc000,b);
   for(int side=0;side<2;side++)begin
    int bank;
    bank=(mode && side)?b:a;
    ppu=side*4096+'h753;addr='h6123;#1;
    if(chr!==((mode?bank%4:(bank&2)+side)*4096+'h753) || preview!==chr ||
       prg[18]!==bank[4] || battery!=={bank[3:2],13'h123})$fatal(1,"bank %d",bank);
   end
  end
  $display("PASS SX16 4096 bank combinations, %0d writes, PRG=%0d CHR=%0d battery=%0d",writes,roms,patterns,rams);
  $finish;
 end
endmodule
