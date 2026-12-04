"""MMC5 one-chip WRAM, 1 MiB PRG, 32 KiB writable CHR."""
from shutil import copytree,copyfile
from prepare_exrom1097 import BOARD as WIDE,OUT as PRIOR,ROOT,edit

OUT=PRIOR.with_name("nes-cart1098")
BOARD=OUT/"ex5r"
OLD=OUT.parent/"nes-cart1092"

def board():
    copytree(OLD/"ex5",BOARD,dirs_exist_ok=True)
    def patch(name,*pairs):edit(BOARD/name,*pairs)
    # Pattern accesses no longer cross the program ROM bridge. Address
    # bit 21 selected CHR ROM and is constant zero on this board.
    for name in ("initial576.sdc","cdc576.sdc"):
        path=BOARD/name
        lines=path.read_text().splitlines(True)
        gone=[s for s in lines if "reader|address_hold[21]" in s]
        assert len(gone)==2 and all("reader|check_response_address[21]" in s for s in gone)
        path.write_text("".join(s for s in lines if s not in gone))
    for file in ("cart_nrom.sv","nes_exrom_voyage1073.sv"):
        copyfile(WIDE/file,BOARD/file)
    patch("cart_nrom.sv",("22'h200000 | chr)","22'h200000 | chr[14:0])"),
          ("assign chr_allow=1'b0;","assign chr_allow=!vram_ce;"))
    for f in ("nes_rom_loader.sv","nes_rom_boot.sv","nes_source_epoch207.sv"):
        patch(f,("21'h140000","21'h100000"))
    patch("nes_rom_loader.sv",("13'h13ff","13'h0fff"))
    patch("nes_rom_spi.sv",("8'h8c,flags","8'h91,flags"),
          ("check_response_address[19:9]==check_request_tag[19:9]",
           "check_response_address[20:9]==check_request_tag[20:9]"))
    patch("nes_rom_service.sv",("wire ppu_rom=ppumem_addr>=22'h200000 && ppumem_addr<22'h240000;","wire ppu_rom=1'b0;"))
    copyfile(OLD/"sx16/nes_source_tile192.sv",BOARD/"nes_source_tile192.sv")
    copyfile(ROOT/"rtl/nes_chr_jump1098.sv",BOARD/"nes_chr_snapshot.sv")
    # Disable the old second work chip. The first chip stays on M9K.
    patch("nes_checkpoint_memory.sv",("state_address[24:13]==12'h1e1","1'b0"),
          ("cpumem_addr[24:13]==12'h1e1","1'b0"))
    patch("nes_probe.sv",("input wire cart_ppu_ready,cart_cpu_ready,","input wire chr_blocked,output wire chr_first,input wire cart_ppu_ready,cart_cpu_ready,"),
          (".cart_ppu_ready(cart_ppu_ready)",".chr_blocked(chr_blocked),.chr_first(chr_first),.cart_ppu_ready(cart_ppu_ready)"))
    patch("rtl/nes.v",("input wire cart_ppu_ready,cart_cpu_ready,","input wire chr_blocked,output wire chr_first,input wire cart_ppu_ready,cart_cpu_ready,"),
          ("wire sprite_wait,sprite_preview699;","""wire rom_wait1098,sprite_preview699;
assign chr_first=div_ppu==1;
wire sprite_wait=rom_wait1098 || chr_blocked;"""),
          (".hold(sprite_wait)",".hold(rom_wait1098)"))
    live=BOARD/"nes_live_joint.sv"
    s=live.read_text()
    patch("nes_live_joint.sv",
          ("wire memory_ready;","wire ram_cleared,internal_ready,chr_first,chr_blocked;\n wire memory_ready=ram_cleared && internal_ready;"),
          ("assign rom_ppu_valid=ppu_from_rom;","assign rom_ppu_valid=memory_ready && ppumem_addr[21:15]==7'h40;"),
          (".ppu_prefetch_valid(game147_prefetch_hint &&", ".ppu_prefetch_valid(1'b0 &&"),
          (".init_done(memory_ready)",".init_done(internal_ready)"),
          (".external_ppu_data(external_ppu_data)",".external_ppu_data(RAM_DATA)"),
          (".state_rdata(state_rdata)",".state_rdata(local_q1098)"),
          ("wire [12:0] scan_addr;", """wire [7:0] local_q1098;
 assign state_rdata=state_address[24:15]==10'h040 && !bat_pending && !bat_read && !bat_write ? RAM_DATA : local_q1098;
wire [12:0] scan_addr;"""),
          (s[s.index(" assign snapshot_ready=1;"):s.index("wire [2:0] native_patch_count181;")],
           """ assign scan_addr=0;
 nes_chr_jump1098 pattern_store(.clk(clk),.reset(reset_request),.paused(paused||boot_hold),
  .first(chr_first),.rendering(|native_display_mask[4:3]),
  .live_read(ppumem_read && rom_ppu_valid),.live_write(ppumem_write && rom_ppu_valid),
  .live_address(ppumem_addr[14:0]),.live_data(ppumem_dout),.state_address(state_address),
  .state_write(state_write),.state_data(state_wdata),
  .start(capture_begin611),.finish(tap_ce && scanline==232 && cycle==1),
  .discard(native_release_frame && (!native_geometry_valid || native_export_error!=0)),
  .retire(retire_commit204 && retire_permitted204),.generation(native_generation+16'd1),.retire_gen(retire_gen204),
  .req(chr_req),.cancel(chr_cancel),.addr(chr_addr),.gen(chr_gen),.ready(chr_ready),.idle(chr_idle),
  .response(chr_reply),.error(chr_error),.data(chr_q),.reply_addr(chr_reply_addr),.reply_gen(chr_reply_gen),
  .can_start(snapshot_ready),.blocked(chr_blocked),.conflict(snapshot_conflict),.cleared(ram_cleared),.unchanged(chr_unchanged),
  .ram_addr(RAM_ADDR),.oe_n(RAM_OE),.we_n(RAM_WE),.drive(sram_drive),.out_data(sram_data),.ram_q(RAM_DATA));
"""))
    patch("nes_checkpoint_spi.sv",("WORDS=2785","WORDS=5857"),("{4'd0,stream_addr[12:1]}","{3'd0,stream_addr[13:1]}"))
    patch("rtl/savestates.vhd",
          ("word_index : unsigned(11","word_index : unsigned(12"),
          ("65,97,98,1122,1378,1634","65,97,225,4321,4577,4833"),
          ("16#3c2000#","16#200000#"),("224,1248,1504,1760,2784","224,4320,4576,4832,5856"),
          ("000015C2","00002DC2"),
          ("Save_RAMAddr <= std_logic_vector(to_unsigned(region_base", """Save_RAMAddr <= std_logic_vector(to_unsigned(16#200000#/32768,10)) &
                   std_logic_vector(word_index(11 downto 0)-to_unsigned(225,12)) & std_logic_vector(subaddr(2 downto 0)) when region=2 else
                   std_logic_vector(to_unsigned(region_base"""),
          ("word_index(11 downto 2)=to_unsigned(2,10)","word_index(12 downto 2)=to_unsigned(2,11)"),
          ("last_word(region),12","last_word(region),13"),
          ("savestate_address/8192,13","savestate_address/16384,12"),("word_index <= to_unsigned(1,12)","word_index <= to_unsigned(1,13)"))

if __name__=="__main__":board()
