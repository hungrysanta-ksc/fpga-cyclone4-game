// VRC6a, direct A0/A1 wiring, 256 KiB PRG and 128 KiB CHR.
module vrc6a1078(input wire clk,reset,ce,write_cpu,preview_write,state_write,
 input wire [15:0] cpu, input wire [7:0] data,input wire [13:0] ppu,lookahead,
 input wire [9:0] state_reg,input wire [2:0] state_lane,input wire [63:0] state_word,
 output wire [7:0] state_byte,output wire [19:0] prg,output wire [17:0] chr,predicted_chr,
 output wire nt_page,nt_internal,ram_enable,irq,output wire [5:0] expansion);
 reg [3:0] bank16;
 reg [4:0] bank8;
 reg [6:0] pages[0:7];
 reg [7:0] mode,latch,count;
 reg [8:0] divider;
 reg enabled,after_ack,cycle_mode,pending;
 reg [2:0] speed;
 wire [3:0] page=cpu[15:12];
 wire [1:0] port=cpu[1:0];
 wire change_chr=page==13 || page==14;
 wire [2:0] index={page==14,port};
 wire change_mode=page==11 && port==3;
 function automatic [6:0] translate(input [13:0] addr,input preview);
   reg [7:0] m;
   reg [2:0] slot;
   reg [6:0] value;
   reg paired,force_low,low_bit;
   begin
     m=(preview && change_mode) ? data : mode;
     slot=addr[12:10]; paired=0;force_low=0;low_bit=0;
     if(addr[13])begin
       case(m[2:0])
         0,6,7:slot={2'b11,addr[11]};
         1,5:slot={1'b1,addr[11:10]};
         default:slot={2'b11,addr[10]};
       endcase
       if(m[5] && (m[1:0]==0 || m[1:0]==3)) begin
         force_low=1;
         case({m[3:2],m[0]})
           0,3:begin slot={2'b11,addr[11]};low_bit=addr[10];end
           1,2:begin slot={2'b11,addr[10]};low_bit=addr[11];end
           4,7:begin slot={2'b11,addr[11]};low_bit=0;end
           5,6:begin slot={2'b11,addr[10]};low_bit=1;end
         endcase
       end
     end else if(m[1:0]==1)begin slot={1'b0,addr[12:11]};paired=1;end
     else if(m[1] && addr[12])begin slot={2'b10,addr[11]};paired=1;end
     value=(preview && change_chr && index==slot) ? data[6:0] : pages[slot];
     if(force_low)value[0]=low_bit;
     else if(paired && m[5])value[0]=addr[10];
     translate=value;
   end
 endfunction
 wire [6:0] mapped=translate(ppu,1'b0);
 assign chr={1'b0,mapped,ppu[9:0]};
 assign predicted_chr={1'b0,translate(lookahead,preview_write),lookahead[9:0]};
 assign nt_internal=ppu[13] && !mode[4];
 assign nt_page=mapped[0];
 assign ram_enable=mode[7];
 assign irq=pending;
 wire [4:0] selected=!cpu[14] ? {bank16,cpu[13]} : cpu[13] ? 5'd31 : bank8;
 assign prg={2'd0,selected,cpu[12:0]};
 wire [63:0] control={speed,pending,cycle_mode,after_ack,enabled,divider,count,latch,mode,bank8,bank16};
 integer k;
 always @(posedge clk)begin
   if(reset)begin
     bank16<=0;bank8<=0;mode<=0;latch<=0;count<=0;divider<=341;
     pending<=0;enabled<=0;after_ack<=0;cycle_mode<=0;speed<=0;
     for(k=0;k<8;k=k+1) pages[k]<=0;
   end else if(state_write)begin
     if(state_reg==32){speed,pending,cycle_mode,after_ack,enabled,divider,count,latch,mode,bank8,bank16}<=state_word;
     if(state_reg==33)for(k=0;k<8;k=k+1) pages[k]<=state_word[k*8 +: 7];
   end else if(ce)begin
     if(enabled)begin
       divider<=divider<=3 ? divider+9'd338 : divider-9'd3;
       if(cycle_mode || divider<=3)begin
         count<=(&count) ? latch : count+1'b1;
         if(&count)pending<=1;
       end
     end
     if(write_cpu)case(page)
       8: bank16<=data[3:0];
       9: if(port==3)speed<=data[2:0];
       11: if(port==3)mode<=data;
       12:bank8<=data[4:0];
       13,14:pages[index]<=data[6:0];
       15:case(port)
         0:latch<=data;
         1:begin pending<=0;{cycle_mode,enabled,after_ack}<=data[2:0];
           if(data[1])begin count<=latch;divider<=341;end
         end
         2:begin enabled<=after_ack;pending<=0;end
       endcase
     endcase
   end
 end
 wire [4:0] level[0:2];
 wire [7:0] voice_byte[0:2];
 genvar v;
 generate for(v=0;v<3;v=v+1)begin:voice
   vrc6_voice1078 #(.SAW(v==2)) osc(.clk(clk),.reset(reset),.ce(ce),
     .wr(write_cpu && page==9+v),.port(port),.data(data),.speed(speed),
     .restore(state_write && state_reg==34+v),.state_word(state_word),
     .lane(state_lane),.saved(voice_byte[v]),.level(level[v]));
 end
 endgenerate
 assign expansion=level[0]+level[1]+level[2];
 assign state_byte=state_reg==32 ? control[8*state_lane+:8] :
   state_reg==33 ? {1'b0,pages[state_lane]} : state_reg==34 ? voice_byte[0] :
   state_reg==35 ? voice_byte[1] : state_reg==36 ? voice_byte[2] : 0;
endmodule

module vrc6_voice1078 #(parameter SAW=0)(input wire clk,reset,ce,wr,restore,
 input wire [1:0] port,input wire [7:0] data,input wire [2:0] speed,lane,
 input wire [63:0] state_word,output wire [7:0] saved,output wire [4:0] level);
 reg [7:0] envelope,acc;
 reg [11:0] period,timer;
 reg [3:0] phase;
 reg active;
 wire [63:0] image={active,phase,acc,timer,period,envelope};
 assign saved=image[lane*8+:8];
 assign level=!active ? 0 : SAW ? acc[7:3] :
   (envelope[7] || phase<=envelope[6:4]) ? {1'b0,envelope[3:0]} : 0;
 always @(posedge clk)begin
   if(reset){active,phase,acc,timer,period,envelope}<=0;
   else if(restore){active,phase,acc,timer,period,envelope}<=state_word;
   else if(ce)begin
     if(active && !speed[0])begin
       if(timer!=0)timer<=timer-1'b1;
       else begin
         timer<=speed[2] ? period>>8 : speed[1] ? period>>4 : period;
         phase<=SAW && phase==13 ? 0 : phase+1'b1;
         if(SAW && phase==13)acc<=0;
         else if(SAW && phase[0])acc<=acc+envelope[5:0];
       end
     end
     if(wr)case(port)
       0:envelope<=data;
       1:period[7:0]<=data;
       2:begin period[11:8]<=data[3:0];active<=data[7];
         if(!data[7])begin phase<=0;acc<=0;end
       end
     endcase
   end
 end
endmodule
