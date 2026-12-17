# SPDX-License-Identifier: MIT
"""Direct immutable path only. Reuse the existing single staging write port."""
from pathlib import Path
import sys
from build_nes_ppu1221 import stage as previous, replace, build


def stage(b):
    previous(b)
    # NTSC post-render and vblank only. Keep every native CPU/cache,
    # mapper, pause, DMC and OAM gate. No admission on the pre-render line.
    replace(b/"rtl/nes.v",[("scanline_ppu>=242 && scanline_ppu<260",
                            "scanline_ppu>=240 && scanline_ppu<260")])
    # Observer only. Compute both drive cases at the same sample as the
    # address and data. Select after two flops using the existing active
    # synchronizer. RUN loss still releases the physical pins immediately.
    replace(b/"nes_sink_bridge165.sv",[
        ("output wire oe_n,dir,", "output wire oe_n,dir,probe_oe,probe_dir,"),
        (" wire bus_oe,bus_dir;", " wire bus_oe,bus_dir;assign probe_oe=bus_oe,probe_dir=bus_dir;")])
    replace(b/"fxpak_nes_screen137_top.sv",[
        (" wire host_cancel_reset;", " wire host_cancel_reset,probe_oe,probe_dir,probe_on,probe_off;"),
        (".bus_drive(consumer_dir&&!consumer_oe)",".bus_drive(probe_on),.idle_bus_drive(probe_off)"),
        (".oe_n(sink_oe204)",".probe_oe(probe_oe),.probe_dir(probe_dir),.oe_n(sink_oe204)"),
        (" assign consumer_oe=", """ assign probe_on=!core_reset && (cart_access ? !SNES_READ_IN :
                   (probe_oe!=bus_oe_n && (probe_oe ? bus_dir : probe_dir)));
 assign probe_off=!core_reset && (cart_access ? !SNES_READ_IN : (!bus_oe_n && bus_dir));
 assign consumer_oe=""")])
    status=b/"nes_screen_status151.sv"
    text=status.read_text().replace("input wire bus_drive,","input wire bus_drive,idle_bus_drive,")
    text=text.replace("drive_sync[1]","sampled_drive")
    text=text.replace("active_sync,drive_sync;","""active_sync,drive_sync,idle_drive;
 wire sampled_drive=active_sync[1] ? drive_sync[1] : idle_drive[1];""")
    text=text.replace("drive_sync<=0;","drive_sync<=0;idle_drive<=0;").replace(
        "drive_sync<={drive_sync[0],bus_drive};","drive_sync<={drive_sync[0],bus_drive};idle_drive<={idle_drive[0],idle_bus_drive};")
    status.write_bytes(text.encode())
    # Same path budget for both asynchronous samples, stage 0 only.
    dest="nes_screen_status151:screen_status|drive_sync[0]"
    replace(b/"board.sdc",[(" {"+dest+"}\n {nes_live_joint:core|storage_fault",
        " {"+dest+"}\n {"+dest.replace("drive_sync","idle_drive")+"}\n {nes_live_joint:core|storage_fault")])
    direct=b/"nes_direct206.sv"
    replace(direct,[
        (" wire pv,td,tv,hit,tile_plan_ready;", """ wire pending,patch;
 wire [10:0] cursor,dest;
 wire [7:0] value;
 wire pv,td,tv,hit,tile_plan_ready;"""),
        (" source(.page963", " source(.pending(pending),.patch(patch),.cursor(cursor),.dest(dest),.value(value),.page963"),
        ("module nes_local1220(", """module nes_local1220(
 input wire pending,patch,input wire [10:0] dest,input wire [7:0] value,output wire [10:0] cursor,"""),
        (" reg reading,serving;", " assign cursor=written[10:0];\n reg reading,serving;"),
        ("   if(owned && state==STREAM && tv && !written[11])",
         """   if(owned && patch)staging[dest]<=value;
   else if(owned && state==STREAM && tv && !written[11])"""),
        ("if(ref_word[31])state<=FROZEN;", "if(ref_word[31] && !pending)state<=FROZEN;")])
    src=b/"nes_source_tile192.sv"
    replace(src,[
        (" input wire hint,", """ input wire [10:0] cursor,output wire pending,patch,
 output wire [10:0] dest,output wire [7:0] value,
 input wire hint,"""),
        (" wire cache_hit,cache_reply;", " wire cache_hit,cache_reply,miss,reserve,advance,invalidate;"),
        (" wire invalidate=", " assign invalidate="),
        (".back_request(arb_request),.back_ready(arb_ready)",".back_request(miss),.back_ready(reserve)"),
        (" assign arb_address={4'h8,tile_address};", """ nes_defer1222 deferred(.clk(clk),.reset(reset),.cancel(invalidate),
   .miss(miss),.query(tile_address),.cursor(cursor),.emitting(out_valid && out_ready),
   .accept(arb_ready),.respond(arb_response),.pair({bg_word,arb_data}),
   .reserve(reserve),.advance(advance),.request(arb_request),.address(arb_address),
   .pending(pending),.patch(patch),.dest(dest),.value(value));"""),
        (" assign tile_ready=cache_hit || (arb_request && arb_ready);"," assign tile_ready=cache_hit || reserve;"),
        (" assign tile_response=cache_reply || arb_response;"," assign tile_response=cache_reply || advance;"),
        (" assign reply_address=cache_reply ? arb_address : arb_reply_address;", " assign reply_address={4'h8,tile_address};"),
        (" assign reply_generation=cache_reply ? tile_generation : arb_reply_generation;", " assign reply_generation=tile_generation;"),
        (" assign reply_data=cache_reply ? cached[7:0] : arb_data;", " assign reply_data=cached[7:0];"),
        (" assign pair_hi=cache_reply ? cached[15:8] : bg_word;", " assign pair_hi=cached[15:8];"),
        (" assign drained=arb_idle;", " assign drained=arb_idle && !pending;")])
    rtl=Path(__file__).resolve().parents[1]/"src/nes/rtl/nes_defer1222.sv"
    src.write_bytes((src.read_text()+"\n"+rtl.read_text()).encode())


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
