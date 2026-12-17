# SPDX-License-Identifier: MIT
"""Immutable 256 KiB PRG + 128 KiB CHR probe, with passive PPU row reuse."""
from pathlib import Path
import sys
from build_nes_local1220 import local,build,replace


def stage(b):
    local(b)
    # Match the pinned 905..975 iNES geometry at the unchanged total size.
    # The previous synthesis shell partitioned the same 384 KiB as 128+256.
    replace(b/"nes_probe.sv",[("21'h01ffff","21'h03ffff"),("20'h3ffff","20'h1ffff")])
    p=b/"cart_nrom.sv"
    s=p.read_text()
    assert s.count("22'h03ffff")==2
    p.write_bytes(s.replace("22'h03ffff","22'h01ffff").replace("21'h1ffff","21'h3ffff").encode())
    p=b/"nes_rom_loader.sv"
    s=p.read_text()
    assert s.count("(|loaded_bytes[19:17])")==4
    p.write_bytes(s.replace("(|loaded_bytes[19:17])","loaded_bytes[18]").replace(
        "{4'h8,loaded_bytes[18],loaded_bytes[16:0]}","{5'h10,loaded_bytes[16:0]}").encode())
    replace(b/"nes_rom_boot.sv",[
        ("(|check_address[19:17])","check_address[18]"),
        ("{4'h8,check_address[18],check_address[16:0]}","{5'h10,check_address[16:0]}"),
        ("raw_check_address[21] && raw_check_address[17],raw_check_address[21] && !raw_check_address[17],raw_check_address[16:0]",
         "raw_check_address[21],raw_check_address[17:0]")])
    replace(b/"nes_rom_service.sv",[("cpu_rom=cpumem_addr<25'h20000","cpu_rom=cpumem_addr<25'h40000"),
        ("output wire native_core_safe,", "output wire [15:0] sample_pair, output wire native_core_safe,"),
        (" assign ppu_data=", " assign sample_pair=selected_row;\n assign ppu_data=")])
    replace(b/"nes_live_joint.sv",[
        ("nes_rom_early rom_service(", "wire [15:0] sample_pair;\nnes_rom_early rom_service(.sample_pair(sample_pair),"),
        ("native_active&&tap_ce&&native_obj_valid&&(native_obj_low||native_obj_high)&&",
         "native_active&&tap_ce&&(native_bg_low||(native_obj_valid&&native_obj_low))&&!ppumem_addr[3]&&"),
        (".cap_data(ppumem_din)",".cap_data(sample_pair)")])
    replace(b/"nes_direct206.sv",[("input wire [7:0] cap_data","input wire [15:0] cap_data")])
    p=b/"nes_source_tile192.sv"
    s=p.read_text()
    a=s.index(" generate if(USE_CACHE)")
    end=s.index(" nes_tile205 #",a)
    # A low-plane request is a complete verified pair on either path.
    s=s[:a]+"""
 wire cache_hit,cache_reply;
 wire [15:0] cached;
 nes_rows1221 rows1221(.clk(clk),.reset(reset),.stop(tile_cancel||denied),
   .start(cap_start),.seal(cap_seal),.capture_gen(cap_generation),
   .sample(cap_sample && immutable),.sample_addr(cap_address),.planes(cap_data),
   .request(tile_request),.generation(tile_generation),.query_addr(tile_address),
   .hit(cache_hit),.reply(cache_reply),.data(cached),
   .back_request(arb_request),.back_ready(arb_ready));
 assign arb_abort=tile_cancel||denied;
 assign arb_address={4'h8,tile_address};
 assign arb_generation=tile_generation;
 assign tile_ready=cache_hit || (arb_request && arb_ready);
 assign tile_idle=arb_idle;
 assign tile_response=cache_reply || arb_response;
 assign tile_error=arb_error;
 assign reply_address=cache_reply ? arb_address : arb_reply_address;
 assign reply_generation=cache_reply ? tile_generation : arb_reply_generation;
 assign reply_data=cache_reply ? cached[7:0] : arb_data;
""" +s[end:]
    s=s.replace("input wire [7:0] cap_data","input wire [15:0] cap_data")
    s=s.replace(".from_rom(arb_response)",".from_rom(tile_response)")
    s=s.replace("assign pair_hi=bg_word;","assign pair_hi=cache_reply ? cached[15:8] : bg_word;")
    rtl=Path(__file__).resolve().parents[1]/"src/nes/rtl/nes_rows1221.sv"
    p.write_bytes((s+"\n"+rtl.read_text()).encode())


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
