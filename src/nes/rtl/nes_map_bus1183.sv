// SPDX-License-Identifier: MIT
// Host-clock side of the bank-$40 verifier. /WR retirement, address and data
// are shared with the existing checked packet bus in nes_sink_bus165.
module nes_map_bus1183(
 input wire clk,reset,active,stop,
 input wire retired,input wire [7:0] op,input wire [15:0] generation,
 input wire write_event,input wire [23:0] addr,input wire [7:0] din,
 output wire [7:0] status
);
 wire command=write_event && addr==24'h00606c;
 wire stream=write_event && addr[23:16]==8'h40 && addr[10:9]!=2'b11;
 wire loading=stream && addr[15:11]==5'h0d;
 wire old_bank=stream && addr[15:11]==5'h0e;
 wire target=stream && addr[15:11]==5'h0c;
 wire cancel=command && din==0;
 wire enabled=active && !reset && !stop;
 reg [15:0] last_final,current_gen;
 reg [1:0] history;
 reg current_valid;
 always @(posedge clk)begin
  if(reset || !active || stop)begin history<=0;current_valid<=0;end
  else if(retired)begin
   current_gen<=generation;current_valid<=1;
   if(op==3)begin
    history<={history[0] && generation==last_final+1'b1,1'b1};
    last_final<=generation;
   end
  end
 end
 wire admissible=enabled && &history && current_valid && current_gen==last_final+1'b1;
 reg busy,region,bank,low_valid,bad,physical;
 reg [7:0] low;
 reg [9:0] low_word;
 wire begin_load=command && din[7:2]==6'h08;
 wire capture=begin_load && admissible && !busy && din[1]==current_gen[0];
 wire seal=command && din==8'h11;
 wire check_base=command && din==8'h12;
 wire check_vram=command && (din==1 || din==2);
 wire base_checked,verified,rejected;
 wire control_bad=command && !cancel && !(capture || (busy && (seal || check_base ||
                  (check_vram && base_checked && din=={7'd0,region}+8'd1))));
 wire protocol_bad=control_bad || (busy && ((loading && !addr[0] && low_valid) ||
                  (loading && addr[0] && (!low_valid || low_word!=addr[10:1])) ||
                  (old_bank && physical) || (target && !physical) || (seal && low_valid)));
 always @(posedge clk)begin
  if(!enabled || cancel)begin busy<=0;bad<=0;low_valid<=0;physical<=0;end
  else begin
   if(protocol_bad || (busy && !admissible))bad<=1;
   if(capture)begin busy<=1;bank<=din[1];region<=din[0];end
   if(loading && busy)begin
    low_valid<=!addr[0];
    if(!addr[0])begin low<=din;low_word<=addr[10:1];end
   end
   if(check_vram && busy && base_checked)physical<=1;
  end
 end
 // An epoch ends on RUN loss/STOP. Admission further requires consecutive
 // checked display ACKs and a checked packet of the following generation.
 nes_map_verify1182 #(.CHECK_BASE_FIRST(1)) verifier(
  .clk(clk),.reset(reset),.stop(stop || cancel || bad || !active),
  .owned(admissible),.start(capture),
  .snapshot_word(loading && addr[0] && busy),.area_seal(seal),.empty_seal(seal),
  .context_id({16'd0,last_final,current_gen,current_gen[0],capture?din[0]:region}),
  .source_index(addr[10:1]),.source_word({din,low}),
  .read_begin(check_base || (check_vram && base_checked)),
  .byte_write(old_bank || target),.byte_offset(addr[10:0]),.bus_data(din),
  .verified(verified),.rejected(rejected),.base_checked(base_checked));
 assign status=!enabled || !admissible || !busy || bad || rejected ? 8'd2 :
               verified && physical && bank==current_gen[0] ? 8'd1 :
               base_checked && !physical ? 8'd3 : 8'd0;
endmodule
