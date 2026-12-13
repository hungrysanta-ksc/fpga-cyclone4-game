# SPDX-License-Identifier: MIT
"""Dedicated direct image. Reuse the slot dictionary and source_tile192."""
import sys
from pathlib import Path
from build_nes_slot1219 import integrate, replace, build


def select(b):
    integrate(b)
    replace(b/"nes_stream1206.sv",[
        ("output wire map_put,obj_put,issue,", "input wire active,output wire needed,output wire map_put,obj_put,issue,"),
        ("[21:0] entries","[23:0] entries"),
        ("reg [21:0] entry;","""reg [23:0] entry;
   // All writes speculative until journal ACK. STOP invalidates both
   // dictionaries by resetting their sizes, even on a partial upload.
   reg [1:0] resident;
   wire [1:0] target=active ? 2'b01 : 2'b10;
   assign needed=issue && !(|(resident & target));"""),
        ("wiping ? {1'b0,q} : {1'b1,key}","wiping ? {entry[23:22],1'b0,q} : {resident|target,1'b1,key}"),
        ("fresh<=ptr==limit", """// At the append sentinel the old key is invalid, including
       // replacement of an unused OBJ slot in a full dictionary.
       resident<=ptr==limit ? 2'b00 : entry[23:22];
       fresh<=ptr==limit"""),
        ("reg [255:0] used_bg;", "assign needed=issue;\n   reg [255:0] used_bg;")])
    replace(b/"nes_port1207.sv",[
        ("wire map_put,obj_put,issue,", "wire needed,map_put,obj_put,issue,"),
        ("issue && plans==128","needed && plans==128"),
        ("else if(issue)plans","else if(needed)plans"),
        (".issue(issue && plans<128)",".issue(needed && plans<128)"),
        ("assign ref_word=aux;", """// Status in the two unused bits is combinational. Sample it
 // on request, then latch only the synchronous 30-bit response.
 assign ref_word={finished,{1'b0,ref_idx}<plans,aux[29:0]};"""),
        ("PACKED_SLOTS && finished && busy","PACKED_SLOTS && busy"),
        ("!reset && !stop && !start && {1'b0,ref_idx}<plans;", "!reset && !stop && !start;")])

def local(b):
    select(b)
    # The two earlier reads (during capture and after detach) are for
    # immutable CHR only. The lease still fences retirement on ARM COMMIT.
    replace(b/"nes_capture_lease201.sv",[
        ("export_permitted && good_release && geometry_valid &&",
         "export_permitted && capturing && capture_ok && (!frame_owned || (generation_ok && geometry_valid)) &&"),
        ("!export_error && !export_release &&","!export_error &&"),
        ("if(!waiting_display && good_release && geometry_valid)", "if(!waiting_display && capturing && capture_ok)")])
    for name in ("nes_native_frame201","nes_native_capture201"):
        replace(b/(name+".sv"),[("input wire ref_req,", "output wire tile_ack,input wire tile_covered,input wire ref_req,")])
    replace(b/"nes_native_frame201.sv",[
        (".retired());",".retired(tile_ack));")])
    replace(b/"nes_port1207.sv",[
        ("input wire ref_req,", "input wire tile_covered,input wire ref_req,"),
        (".failed(failed||reject)",".failed(failed||reject||(!write_n && read_n && address==24'h006062 && !tile_covered))")])
    replace(b/"nes_native_frame201.sv",[(" cart(.ref_req", " cart(.tile_covered(tile_covered),.ref_req")])
    replace(b/"nes_native_capture201.sv",[
        ("input wire tile_covered,","output wire tile_abort,input wire tile_covered,"),
        (" wire invalidate;", " wire invalidate;\n assign tile_abort=invalidate;"),
        (".stop(1'b0),.capture_begin", ".stop(cart_stop),.capture_begin")])
    connections=".tile_abort(tile_abort),.tile_ack(tile_ack),.tile_covered(tile_covered),"
    replace(b/"nes_live_joint.sv",[
        ("wire ref_req,ref_wait", "wire tile_abort,tile_ack,tile_covered;\n wire ref_req,ref_wait"),
        ("native_frame(.early_read", "native_frame("+connections+".early_read"),
        ("direct_path(.early_read(early_read)", "direct_path("+connections+".early_read(early_read || raw_lease1190)")])
    p=b/"nes_direct206.sv"
    s=p.read_text()
    # This image is exclusively the direct display path. Keep the production
    # E9/bulk image separate. No second ARM descriptor protocol in parallel.
    a=s.index(" wire batch_host")
    z=s.index(" nes_source_tile192 #")
    engine=s[z:s.index(" nes_tile_bulk206 bulk")]
    engine=engine.replace(".stop(nc)",".stop(nc || tile_abort)")
    engine=engine.replace("lease_valid||early_read","allow")
    new=s[:a].replace("module nes_direct206(", "module nes_direct206(input wire tile_abort,tile_ack,output wire tile_covered,")
    new=new.replace("wire nes_error=lease_fault||tile_fault||core_fault;", "wire nes_error=lease_fault||tile_fault||core_fault||batch_fault;")
    new=new.replace("transport_fault||spi_fault||batch_fault||bulk_fault||consume_error||command_error","transport_fault")
    new=new.replace("wire spi_fault,batch_fault,bulk_fault,tile_fault,consume_error,command_error;","wire batch_fault,tile_fault;")
    new=new[:new.index("// Production")]+"// Dedicated direct diagnostic image, staged tile DMA aperture.\n"+new[new.index("module nes_direct206"):]
    new+="""
 wire pv,td,tv,hit,tile_plan_ready;
 wire [1:0] pk,tk;wire [9:0] slot,ts;wire [13:0] tag;
 wire [47:0] rows;wire [7:0] mask,pixels;wire [15:0] tg;
 wire [4:0] ti;wire [5:0] tl;
 wire permit=1,otready=1,short_bg660=1,hint=0;wire hint_ready;
 wire [13:0] hint_tag=0;wire [7:0] hint_mask=0,altmask=0;
 wire [111:0] tags=0;wire [15:0] pg=captured_generation;
 wire allow=(early_read||lease_valid) && !tile_abort;
 assign spi_selected=0,spi_miso=0;
 assign first905=0,ret905=tile_ack,units905=0,writer903=0,reader903=0;
 assign ready903=plan_closed,snap903=0,kind903=0,token903=0;
 assign binding1187=td && pk==0,ending1187=retire_commit;
 assign binding_gen=pg,binding_tag=tag,binding_slot=slot,unsupported1187=0;
 assign accepted1034=pv && tile_plan_ready,group1034=accepted1034;
 assign retire_generation=pg;
 assign oe_n=!hit,dir=hit;
 nes_local1220 local_plan(.clk(nes_clk),.reset(nr),.stop(nc || tile_abort),
   .allow(allow),.gen(pg),.display_ack(tile_ack),.retire(retire_commit),
   .plan_valid(pv),.plan_ready(tile_plan_ready),.tile_done(td),.kind(pk),
   .fault(batch_fault),.data(data_out),.ready(plan_closed),.covered(tile_covered),.*);
"""
    rtl=Path(__file__).resolve().parents[1]/"src/nes/rtl/nes_local1220.sv"
    p.write_bytes((new+engine+"endmodule\n"+rtl.read_text()).encode())


    # Boot SPI chip selection belongs to the memory clock. Catch even a
    # short collision; only release its host cancellation synchronously.
    replace(b/"nes_live_joint.sv",[
        ("assign out_native_spi_fault=native_spi_fault||direct_fault204||spi_collision204;", """
 reg [1:0] collision_release;
 always @(posedge host_clk or posedge spi_collision204)
   if(spi_collision204)collision_release<=3;
   else collision_release<={collision_release[0],1'b0};
 assign out_native_spi_fault=native_spi_fault||direct_fault204||collision_release[1];""")])
    timing(b)


def timing(b):
    # fit01 MAP folded the DAC releases into these existing identical
    # reset chains. Keep the exact single-pin assertions for the survivors.
    core="nes_live_joint:core|"
    direct=core+"nes_direct206:direct_path|nes_domain_reset124:"
    spi=core+"nes_domain_reset124:native_spi_release|release_reset"
    for name in ("cdc181.sdc","cdc576.sdc","cdc611.sdc"):
        path=b/name
        lines=[]
        for line in path.read_text().splitlines():
            if any(dead in line for dead in ("nes_plan_spi200:endpoint","nes_plan_batch206:transport",
                    "nes_tile_bulk206:bulk",":hcancel|")):
                continue
            line=line.replace("nes_dac162:audio|nes_release[",direct+"nrelease|release_reset[")
            for i,live in enumerate([direct+"hrelease|release_reset",spi]):
                for old in ("nes_dac162:audio|dac_release",direct+"hrelease|release_reset",spi):
                    line=line.replace(old+f"[{i}]",live+f"[{i}]")
            if line.startswith("set_false_path -to [cdc576_pin") and line in lines:
                continue
            lines.append(line)
        path.write_bytes(("\n".join(lines)+"\n").encode())
    s=b/"board.sdc"
    raw=s.read_text()
    # The timing analyzer may unmerge a reset chain after MAP. Mark each
    # existing async clear of the first two local release flops only.
    sync="""
foreach dst {
 {nes_screen_status151:screen_status|drive_sync[0]}
 {nes_live_joint:core|storage_fault[0]}
 {nes_live_joint:core|nes_native_mailbox165:native_prepared|up_src[0]}
 {nes_live_joint:core|nes_native_queue1191:native_records|nes_native_mailbox165:cdc|up_dst[0]}
} {
 set d [cdc181_exact $dst]
 set_max_delay 11.904 -from [get_clocks nes] -to $d
 set_false_path -hold -from [get_clocks nes] -to $d
}
foreach chain {stream_reset|release_reset audio|dac_release core|direct_path|hrelease|release_reset core|native_spi_release|release_reset core|collision_release} {
 foreach i {0 1} {
  set pin [get_pins -nowarn [format {%s[%d]|clrn} $chain $i]]
  if {[get_collection_size $pin]==1} {set_false_path -to $pin}
 }
}
"""
    # No old host-domain E9 diagnostic snapshot in this image.
    s.write_bytes((raw[:raw.index("foreach i")] + raw[raw.index("# The sampled pair"):]+sync).encode())


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),local))
