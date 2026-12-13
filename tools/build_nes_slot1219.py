# SPDX-License-Identifier: MIT
"""Direct slot references and legacy full plans share the same E9 consumer."""
from pathlib import Path
import sys
from build_nes_service1218 import shared, replace, build


def slots(b):
    # Rows are committed strictly in order by patch_rows181. At every
    # eighth row store a sliding 16-bit span in the unused half of the BG
    # FIFO. No OBJ checks before the last row and the last BG dequeue.
    p=b/"nes_stream1206.sv"
    s=p.read_text()
    replace(p,[
        ("fifo[0:127]", "fifo[0:255]"),
        ("reg [7:0] ptr,found;", "reg [7:0] ptr;wire [7:0] found=ptr;"),
        ("found<={1'b0,free_index};","ptr<={1'b0,free_index};"),
        ("           found<=ptr;\n",""),
        ("begin found<=ptr;state<=EMIT;end","state<=EMIT;"),
        ("reg [223:0] patches;", """reg [14:0] history;
 wire store_span=line && &y[2:0];
 wire [7:0] destination=store_span?{3'b100,y[7:3]}:{1'b0,wr[6:0]};
 wire [25:0] datum=store_span?{10'd0,patched,history}:{cx[5],grp,cx[4:0],cell_in};"""),
        ("patches<=0;", "history<='1;"),
        ("if(patched)patches[y]<=1;", "history<={patched,history[14:1]};"),
        ("       fifo[wr[6:0]]<={cx[5],grp,cx[4:0],cell_in};",
         "       if(store_span)fault<=1;"),
        ("         cell_q<=fifo[rd[6:0]];rd", "         rd"),
        (s[s.index(" // Select one aligned"):s.index(" // POP and CHECK")],""" // Read once at CHECK, validate while searching slot zero. The
 // sentinel bytes protect the eight rows above and below the image.
 wire [8:0] top=piece[21:13]+9'd8;
 wire [7:0] src_addr=object?{3'b100,top[7:3]}:{1'b0,rd[6:0]};
 always @(posedge clk)begin
   if(!reset && !stop && !fault && !start && state!=IDLE && (copying || store_span))
     fifo[destination]<=datum;
   if(state==POP || state==CHECK)cell_q<=fifo[src_addr];
 end
 wire [15:0] span=top[7:3]==28?{8'hff,history[14:7]}:cell_q[15:0];
 wire [7:0] blocked=span[top[2:0]+:8];
 wire [7:0] selected;
 assign selected=piece[37]?{piece[38],piece[39],piece[40],piece[41],piece[42],piece[43],piece[44],piece[45]}:piece[45:38];
 wire bad_mask=top>231 || selected==0 || |(selected & blocked);
"""),
        ("         if(bad_mask(piece,patches))fault<=1;\n",""),
        ("       SEARCH:if(ptr==limit)", "       SEARCH:if(object && ptr==0 && bad_mask)fault<=1;\n       else if(ptr==limit)")])
    # No extra output latch: OBJ is stable until ADVANCE. Store its OAM
    # word one beat later when a descriptor occupies the first write.
    replace(b/"nes_side1210.sv",[
        (" reg [31:0] saved;\n",""),
        ("pending ? saved : issue ? descriptor : oam","issue ? descriptor : oam"),
        ("saved_index<=oam_index;saved<=oam;","saved_index<=oam_index;")])


EXPORT="""input wire ref_req,input wire [6:0] ref_idx,
 output wire ref_wait,ref_live,output wire [31:0] ref_word,output wire [15:0] ref_gen,"""
FETCH=EXPORT.replace("input wire","output wire").replace("output wire ref_wait","input wire ref_wait").replace(
    "output wire [31:0]","input wire [31:0]").replace("output wire [15:0]","input wire [15:0]")
BIND=".ref_req(ref_req),.ref_idx(ref_idx),.ref_wait(ref_wait),.ref_live(ref_live),.ref_word(ref_word),.ref_gen(ref_gen),"


def route(b):
    # The frozen journal, not the possibly newer collector, owns generation.
    replace(b/"nes_window1207.sv",[("output wire retired,", "output wire [15:0] ref_gen,output wire retired,"),
        (" assign busy=", " assign ref_gen=gen;\n assign busy=")])
    for name in ("nes_port1207","nes_native_frame201","nes_native_capture201"):
        replace(b/(name+".sv"),[("output wire hreq,hwe,",EXPORT+"output wire hreq,hwe,")])
    replace(b/"nes_port1207.sv",[
        (".read_index(address[9:2])",".read_index(ref_req && !ref_wait ? {1'b0,ref_idx}:address[9:2])"),
        (" wire health=", """ // Cartridge reads retain priority. A reference never addresses OAM.
 assign ref_wait=side_select && !read_n;
 assign ref_word=aux;
 assign ref_live=PACKED_SLOTS && finished && busy && !fault && !failed && !reject &&
                 !reset && !stop && !start && {1'b0,ref_idx}<plans;
 wire health=""")])
    replace(b/"nes_native_frame201.sv",[(" cart(.hreq", " cart("+BIND+".hreq")])
    replace(b/"nes_live_joint.sv",[
        ("nes_native_capture201 native_frame(","""wire ref_req,ref_wait,ref_live;
 wire [6:0] ref_idx;wire [31:0] ref_word;wire [15:0] ref_gen;
 nes_native_capture201 native_frame("""+BIND),
        ("nes_direct206 direct_path(","nes_direct206 direct_path("+BIND)])
    replace(b/"nes_direct206.sv",[("module nes_direct206(","module nes_direct206("+FETCH),
        ("nes_plan_batch206 transport(","nes_plan_batch206 transport("+BIND)])

def decoder(b):
    p=b/"nes_plan_batch206.sv"
    s=p.read_text()
    # A compact descriptor and an extended descriptor differ by one byte
    # before the generation. Normalize the common fields at decode time.
    replace(p,[
        ("module nes_plan_batch206(", "module nes_plan_batch206("+FETCH),
        ("ENDING=6;","ENDING=6,LOOKUP=7;"),
        ("reg [3:0] alt_index;", """reg [3:0] alt_index;
 reg indexed;
 reg [6:0] request_index;
 assign ref_idx=request_index;
 assign ref_req=!nr && !nc && state==LOOKUP;
 wire use_ref=indexed && state==CAPTURE && at==4;
 wire [5:0] field_no=shortform && at!=0 ? at+6'd1 : at;
 wire [9:0] following=offset+1'b1;"""),
        ("wire shape_ok=!bad&&length==(shortform?", "wire shape_ok=!bad&&length==(indexed?6'd4:shortform?"),
        ("offset+{4'd0,length}<=batch_length&&remaining!=0&&","remaining!=0&&"),
        ("(remaining==1 ? offset+{4'd0,length}==batch_length : offset+{4'd0,length}<batch_length)",
         "(remaining==1 ? offset==batch_length : offset<batch_length)"),
        ("wire lease_ok=lease_valid&&plan_generation==lease_generation;",
         """wire lease_ok=lease_valid && plan_generation==lease_generation &&
    (!indexed || (ref_live && ref_gen==plan_generation));"""),
        ("9'(offset+{4'd0,at})","offset[8:0]"),
        ("shortform<=0;closed<=0;", "shortform<=0;indexed<=0;closed<=0;"),
        ("if(offset+{4'd0,at}>=batch_length", "if(offset>=batch_length"),
        ("&&(offset+{4'd0,at}>=batch_length", "&&(offset>=batch_length"),
        (s[s.index("    CAPTURE:begin"):s.index("      1:begin plan_alt_mask")],"""    LOOKUP:if(!ref_wait || !lease_ok)begin
     if(!lease_ok)nf<=1;
     else state<=CAPTURE;
    end
    CAPTURE:begin
     if(!use_ref)offset<=following;
     if(use_ref)begin
      // Reuse the existing decoder's immutable register through tile_done.
      if(ref_word[31:30]!=0)bad<=1;
      plan_kind<={1'b0,ref_word[29]};
      plan_slot<={2'b0,ref_word[28:21]};
      plan_tag<={1'b0,ref_word[20:8]};
      plan_mask<=ref_word[7:0];
     end else if(indexed && at==3)begin
      request_index<=data[6:0];if(data[7])bad<=1;
     end else case(field_no)
      0:begin
       indexed<=data==8'h84;shortform<=data[7];plan_kind<=data[1:0];
       if(data[6:2]!=0 && data!=8'h84)bad<=1;
       if(data[7])begin
        length<=data==8'h84 ? 6'd4:data[1]?6'd3:data[0]?6'd8:6'd7;
        plan_alt_mask<=0;plan_slot<=0;plan_tag<=0;
        plan_mask<=data[1]?8'd0:8'hff;plan_rows<=data[1]?48'd0:48'hff6b646d2240;
       end
      end
"""),
        ("     endcase\n     end\n     if(at==length-1)state<=CHECK;", """     endcase
     if(indexed && at==3)begin at<=4;state<=LOOKUP;end
     else if(use_ref || at==length-1)state<=CHECK;"""),
        ("remaining<=remaining-1'b1;offset<=offset+{4'd0,length};", "remaining<=remaining-1'b1;"),
        ("((state==READY||state==RUN||state==ENDING)&&!lease_ok) ||", "((state==READY||state==RUN||state==ENDING||state==LOOKUP)&&!lease_ok) ||")
        ])



def early(b):
    # The journal normally retires *before* export COMMIT. Reuse the
    # existing generation/epoch registers only in the absence of an owner.
    # Neither export, retire_permitted nor the input ACK sees early_read.
    replace(b/"nes_capture_lease201.sv",[
        ("output wire release_frame,", "output wire early_read,release_frame,"),
        (" assign lease_valid=valid_source;", """ assign lease_valid=valid_source;
 assign early_read=export_permitted && good_release && geometry_valid &&
                   !export_error && !export_release && captured_generation==capture_generation &&
                   captured_epoch==capture_epoch;"""),
        ("   if(export_release)begin", """   if(!waiting_display && good_release && geometry_valid)begin
     captured_epoch<=capture_epoch;captured_generation<=capture_generation;
   end
   if(export_release)begin""")])
    replace(b/"nes_native_capture201.sv",[
        ("output wire effective_release,", "output wire early_read,effective_release,"),
        (" ownership("," ownership(.early_read(early_read),")])
    replace(b/"nes_live_joint.sv",[
        ("wire ref_req,ref_wait,ref_live;", "wire ref_req,ref_wait,ref_live,early_read;"),
        ("nes_native_capture201 native_frame(", "nes_native_capture201 native_frame(.early_read(early_read),"),
        ("nes_direct206 direct_path(", "nes_direct206 direct_path(.early_read(early_read),")])
    replace(b/"nes_direct206.sv",[
        ("module nes_direct206(","module nes_direct206(input wire early_read,"),
        ("nes_plan_batch206 transport(","nes_plan_batch206 transport(.early_read(early_read),"),
        (".frame_owned(lease_valid),.geometry_valid(lease_valid)",
         ".frame_owned(lease_valid||early_read),.geometry_valid(lease_valid||early_read)")])
    replace(b/"nes_plan_batch206.sv",[
        ("module nes_plan_batch206(","module nes_plan_batch206(input wire early_read,"),
        (" reg indexed;", """ reg indexed,ref_group;
 always @(posedge nes_clk)begin
   if(nr || nc || (end_valid && end_ready))ref_group<=0;
   else if(indexed && plan_valid && plan_ready)ref_group<=1;
 end"""),
        ("wire lease_ok=lease_valid && plan_generation==lease_generation &&",
         """// Only a checked reference and its trailing fence may use the
 // sealed capture. Preserve the normal generation check at EA.
 wire early=early_read && ref_live && (indexed || (ref_group && plan_kind==3));
 wire lease_ok=(lease_valid || early) && plan_generation==lease_generation &&"""),
        ("(!indexed || (ref_live && ref_gen==plan_generation))",
         "(!(indexed || early) || (ref_live && ref_gen==plan_generation))")])


def postcommit(b):
    shared(b)
    slots(b)
    route(b)
    decoder(b)


def integrate(b):
    postcommit(b)
    early(b)


if __name__=="__main__":
    if sys.argv[2:] not in ([],["--postcommit-only"]):
        raise SystemExit("usage: build_nes_slot1219.py OUT [--postcommit-only]")
    raise SystemExit(build(Path(sys.argv[1]),postcommit if sys.argv[2:] else integrate))
