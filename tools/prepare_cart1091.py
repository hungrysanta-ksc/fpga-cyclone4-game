"""Bound the last non-consuming tick on the two faulting board profiles."""
from shutil import copytree
from prepare_cart1090 import OUT as PRIOR, ROOT, edit

OUT=PRIOR.with_name("nes-cart1091")
BOARDS={"ff2":PRIOR/"board","mickey":PRIOR.parent/"nes-compat1069/board-4"}


def board(which):
    dst=OUT/which
    copytree(BOARDS[which],dst,dirs_exist_ok=True)
    cpu=which=="ff2"
    ready="rom_cpu_valid" if cpu else "rom_ppu_valid || rom_fault"
    for f in ("nes_probe.sv","rtl/nes.v"):
        edit(dst,f,("output wire game160_restart_hint,","input wire cart_byte_ready,\noutput wire game160_restart_hint,"))
    edit(dst,"nes_probe.sv",("NES core(","NES core(.cart_byte_ready(cart_byte_ready),"))
    edit(dst,"nes_live_joint.sv",(" nes_probe dut(.*);",f" wire cart_byte_ready={ready};\n nes_probe dut(.*);"))
    # No CPU, cart or PPU CE may repeat. Reader, age and STOP remain live.
    if cpu:
        condition="""div_cpu==11 && !ppu_ce && mr_int && prg_addr[15] && prg_allow"""
    else:
        # Keep the live CHR address independent of the speculative hint
        # (which may depend on PPU bus data). Keep both sprite planes on
        # the committed bank. The background hint can still preview writes.
        condition="""div_ppu==3 && !cpu_ce && !cart_ce && ppumem_read &&
    sprite_preview699 && !cycle[0] && ppumem_addr[21:17]==5'h10"""
        edit(dst,"rtl/nes.v",("wire sprite_preview699,sprite_high703;","wire sprite_high703;"),
             ("assign ppumem_addr  = sprite_preview699 ? mapper_preview703 : chr_linaddr;",
              "assign ppumem_addr  = chr_linaddr;"),
             (".game158_preview_write(mw_int && !reset_noSS)",".game158_preview_write(mw_int && !reset_noSS && !(sprite_preview699 || sprite_high703))"),
             ("{mapper_preview703[21:4],1'b1,mapper_preview703[2:0]}","{chr_linaddr[21:4],1'b1,chr_linaddr[2:0]}"))
    signals="wire cart_hold;" if cpu else "wire cart_hold,sprite_preview699;"
    edit(dst,"rtl/nes.v",
         ("assign corepaused = corepause_active;",f"""assign corepaused = corepause_active;
{signals}
wire cart_window=!reset_noSS && !corepause_active && {condition};
nes_sprite_wait1069 wait_rom(.clk(clk),.reset(reset_noSS),.eligible(cart_window),
 .response_valid(cart_byte_ready),.hold(cart_hold));"""),
         ("if (~freeze_clocks | ~(div_ppu == (div_ppu_n - 1'b1))) begin",
          "if (!cart_hold && (~freeze_clocks | ~(div_ppu == (div_ppu_n - 1'b1)))) begin"),
         ("div_sys <= div_sys + 1'b1;","if(!cart_hold)div_sys <= div_sys + 1'b1;"),
         ("if (!cpu_ce) begin\n\t\t\topen_bus_data","if (!cpu_ce && !cart_hold) begin\n\t\t\topen_bus_data"))
    if cpu:
        edit(dst,"rtl/nes.v",("assign rom_cpu_sample=((","assign rom_cpu_sample=!cart_hold && (("))
    with (dst/"rtl/nes.v").open("a") as f:
        f.write("\n"+(ROOT/"rtl/nes_sprite_wait1069.sv").read_text())


def arm(mode):
    link=OUT/mode/"link"
    copytree(PRIOR/mode/"link",link,dirs_exist_ok=True)
    if mode=="debug":
        for name in ("nes_checkpoint112.c","nes_menu_diagnostic.c"):
            edit(link/"src",name,("debug1090","debug1091"))
        edit(link/"src","nes_checkpoint112.c",("DEBUG1090","DEBUG1091"))
        edit(link/"src","nes_budget210.c",("edition=1090","edition=1091"))
        (link/"src/nes_h1_stm32.c").touch()


if __name__=="__main__":
    import sys
    for name in sys.argv[1:] or [*BOARDS,"debug","release"]:
        board(name) if name in BOARDS else arm(name)
