"""Board-specific 128 KiB PRG wiring; preserve the source ROM and SRAM identity."""
from shutil import copytree, copyfile
from prepare_mixed1067 import prepare as pins, OUT as PIN
from prepare_mixed_arm1068 import OUT as PREV
from prepare_nes_kirby1023 import edit

OUT = PREV.parent / "nes-compat1069"


def tetris(m):
    assert m in (1, 4)
    rom = m == 4
    base = PREV.parent / ("nes-pair1054/board-rom" if rom else "nes-mmc1-1065/board-zelda")
    dst = OUT / f"board-{m}"
    copytree(base, dst, dirs_exist_ok=True)
    pins(m)
    copyfile(PIN/f"pins-{m}/cart_nrom.sv", dst/"cart_nrom.sv")
    old,new=("c0000","40000") if rom else ("40000","20000")
    for file in ("nes_source_epoch207.sv","nes_rom_boot.sv","nes_rom_loader.sv"):
        edit(dst,file,(f"20'h{old}",f"20'h{new}"))
    edit(dst,"nes_probe.sv",("21'h07ffff" if rom else "21'h03ffff","21'h01ffff"))
    edit(dst,"nes_rom_service.sv",("25'h80000" if rom else "25'h40000","25'h20000"))
    edit(dst,"nes_rom_spi.sv",("snapshot<={8'h7c" if rom else "snapshot<={8'h85",
                               "snapshot<={8'h89" if rom else "snapshot<={8'h8a"))
    if rom:
        # Same descriptor selectors as the routed mixed boards; the rest of
        # the ROM-only tile producer and its cache are retained.
        lane=(PREV/"lanes-192/nes_tile205.sv").read_text()
        stock=(PREV/"board-192/nes_tile205.sv").read_text()
        assert (dst/"nes_tile205.sv").read_text()==stock
        (dst/"nes_tile205.sv").write_text(lane)
        edit(dst,"nes_rom_loader.sv",("loaded_bytes[19]?","loaded_bytes[17]?"),
             ("{3'd0,loaded_bytes[18:0]}","{5'd0,loaded_bytes[16:0]}"))
        edit(dst,"nes_rom_boot.sv",("check_address[19] ?", "check_address[17] ?"),
             ("{1'b1,2'b0,check_address[18:0]}", "(22'h200000 | check_address[16:0])"),
             ("{raw_check_address[21],raw_check_address[18:0]}", "{2'b0,raw_check_address[21],raw_check_address[16:0]}"))
        edit(dst,"nes_rom_service.sv",("22'h240000","22'h220000"))
        edit(dst,"nes_rom_spi.sv",("response_address[18:9]==check_request_tag[18:9]","response_address[19:9]==check_request_tag[19:9]"))
    else:
        edit(dst,"nes_rom_loader.sv",("12'h3ff","12'h1ff"))
        edit(dst,"nes_rom_boot.sv",(".rom_address(layout(rom_address))",".rom_address({5'd0,rom_address[16:0]})"))
        constraints=dst/"cdc576.sdc"
        lines=constraints.read_text().splitlines(keepends=True)
        unused=[]
        for bit in range(17,22):
            pair=[line for line in lines if f"|address_hold[{bit}]}}" in line]
            assert len(pair) in (0,2) and all(f"|check_response_address[{bit}]}}" in line for line in pair)
            unused.extend(pair)
        constraints.write_text("".join(line for line in lines if line not in unused))
    return dst

def metal():
    dst=OUT/"board-192"
    copytree(PREV/"lanes-192",dst,dirs_exist_ok=True)
    top=dst/"rtl/nes.v"
    text=top.read_text()
    assert text.count("output wire sprite_preview699")==0
    for file in ("rtl/nes.v","nes_probe.sv"):
        edit(dst,file,("output wire game160_restart_hint,","input wire cart_ppu_ready,\noutput wire game160_restart_hint,"))
    edit(dst,"nes_probe.sv",(".rom_cpu_address_valid(rom_cpu_address_valid)",".cart_ppu_ready(cart_ppu_ready),.rom_cpu_address_valid(rom_cpu_address_valid)"))
    edit(dst,"nes_live_joint.sv",(" nes_probe dut(.*);"," wire cart_ppu_ready=rom_ppu_valid;\n nes_probe dut(.*);"))
    edit(dst,"rtl/nes.v",("if (~freeze_clocks | ~(div_ppu == (div_ppu_n - 1'b1))) begin","if (!sprite_wait && (~freeze_clocks | ~(div_ppu == (div_ppu_n - 1'b1)))) begin"),
         ("div_sys <= div_sys + 1'b1;","if(!sprite_wait)div_sys <= div_sys + 1'b1;"),
         ("assign corepaused = corepause_active;", """assign corepaused = corepause_active;
wire sprite_wait;
wire wait_eligible=!reset_noSS && !corepause_active && !cpu_ce && !cart_ce &&
   div_ppu==3 && ppumem_read && ppumem_addr[21:18]==4'h8 &&
   sprite_preview699 && !cycle[0];
nes_sprite_wait1069 wait_rom(.clk(clk),.reset(reset_noSS),.eligible(wait_eligible),
 .response_valid(cart_ppu_ready),.hold(sprite_wait));"""))
    edit(dst,"rtl/nes.v",("wire sprite_preview699,sprite_high703;","wire sprite_high703;"),
         ("wire sprite_wait;","wire sprite_wait,sprite_preview699;"))
    # The saved dialogue switches CHR in sprite fetch time. A prediction of
    # the next MMC3 bank must not submit a request for the current sprite.
    # Both planes use the bank already visible to the PPU; BG hints keep
    # the original write bypass and all independent sample-edge tag checks.
    edit(dst,"rtl/nes.v",("= sprite_preview699 ? mapper_preview703 : chr_linaddr;","= chr_linaddr;"),
         (".game158_preview_write(mw_int && !reset_noSS)",".game158_preview_write(mw_int && !reset_noSS && !(sprite_preview699 || sprite_high703))"),
         ("{mapper_preview703[21:4],1'b1,mapper_preview703[2:0]}","{chr_linaddr[21:4],1'b1,chr_linaddr[2:0]}"))
    from pathlib import Path
    # Keep the small bounded controller with its consuming NES module.
    with top.open("a") as f:f.write((Path(__file__).resolve().parents[1]/"rtl/nes_sprite_wait1069.sv").read_text())
    # A byte-read receipt exists only while the snapshot is held. The copy
    # address is dead then; a new scan primes it before valid_scan is set.
    edit(dst,"nes_chr_snapshot.sv",(" reg [WIDTH-1:0] read_index;",""),
         ("BASE | read_index","BASE | prior"),("error<=0;read_index<=0;","error<=0;"),
         ("if(accept)read_index<=","if(accept)prior<="))
    # This 192 board places its four writable banks at their natural CHR
    # offsets. Keep the NES write-enable and nametable decode independent.
    cart=dst/"cart_nrom.sv"
    text=cart.read_text()
    start=text.index("assign chr_aout =\n")
    end=text.index(";",start)
    assert "mapper192 & chr_ram_cs" in text[start:end] and ".flags(32'd192)" in text
    cart.write_text(text[:start]+"assign chr_aout = {4'h8,chrsel[7:0],chr_ain[9:0]}"+text[end:])
    edit(dst,"cart_nrom.sv",
         ("(game148_chr_offset[17:12]==6'd2) ? (22'h202000 | (game148_chr_offset & 22'h000fff)) : (22'h200000 | (game148_chr_offset & 22'h03ffff))","{4'h8,game148_chr_offset[17:0]}"),
         ("(ca ? (22'h202000 | (mc & 22'h000fff)) : (22'h200000 | (mc & 22'h03ffff)))","mc"))
    # With left BG disabled, only a visible sprite pixel in x=0..7 can
    # distinguish a shared left window from the independent NES windows.
    edit(dst,"nes_patch_capture181.sv",("output reg non_backdrop,","output reg non_backdrop,output wire left_ink,"),
         ("assign row_finish=", "assign left_ink=pixel_valid && dot<10 && color!=backdrop;\n assign row_finish="))
    edit(dst,"nes_native_frame201.sv",("wire non_backdrop;","wire non_backdrop,left_ink;"),
         (".backdrop(palette[5:0]),",".left_ink(left_ink),.backdrop(palette[5:0]),"),
         (".non_backdrop(non_backdrop),.blank_no_fetch", ".left_ink(left_ink),.non_backdrop(non_backdrop),.blank_no_fetch"))
    edit(dst,"nes_native_raster181.sv",("input wire non_backdrop,", "input wire non_backdrop,left_ink,"),
         ("line_mask==0 &&","(line_mask & 8'hf9)==0 &&"),
         ("display_mask!=0 &&", "(display_mask & 8'hf9)!=0 &&"),
         ("display_mask[2]!=display_mask[1]","!display_mask[2] && display_mask[1]"),
         ("if(midline &&", "if(in_row && left_ink && line_mask[4:1]==4'b1110)row_bad<=1;\n   if(midline &&"),
         ("{2{line_mask[1]}}","{2{line_mask[3] && line_mask[1]}}"))
    return dst


if __name__=="__main__":
    for m in (1,4): tetris(m)
    metal()
