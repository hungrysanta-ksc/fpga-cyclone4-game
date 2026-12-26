# SPDX-License-Identifier: MIT
"""Namco 163 with 512 KiB PRG ROM, 256 KiB CHR SRAM and 8 KiB battery RAM."""
from prepare_boards1311 import PROBES, REPO, edit
from shutil import copytree
import sys

OUT = PROBES/'nes-window1413'
BASE = PROBES/'nes-cart1160/fit-gaidenH/inputs'


def board(trial, *, palette_ram=True):
    b = OUT/trial/'n19r'
    copytree(BASE, b)
    if palette_ram:
        # Avoid routing a second 192-bit snapshot alongside the N163 wave
        # and bank restore ports. This only changes the output rasterizer.
        from build_nes_palette1242 import palette
        palette(b)
    edit(b/'board.qsf',('NUM_PARALLEL_PROCESSORS 4','NUM_PARALLEL_PROCESSORS 2'))
    edit(b/'nes_rom_spi.sv',("8'hb8,flags","8'hbe,flags",2))
    edit(b/'nes_rom_loader.sv',("21'h100000","21'h080000"), ("12'hfff","12'h7ff"))
    for file in ('nes_rom_boot.sv','nes_source_epoch207.sv'):
        edit(b/file,("21'h100000","21'h080000"))
    # The immutable game ROM is now at most 0x7ffff. The original
    # 1 MiB reader bit 19 is tied low; keep all 19 active address bits timed.
    c=b/'cdc576.sdc'
    lines=c.read_bytes().splitlines(keepends=True)
    unused=[x for x in lines if b'address_hold[19]' in x]
    assert len(unused)==2 and all(b'check_response_address[19]' in x for x in unused)
    c.write_bytes(b''.join(x for x in lines if x not in unused))
    # As on m5j, the physical game reader is dedicated to PRG. Keep the
    # live-address miss path and its deadline check, with one replay slot.
    f = b/'nes_rom_service.sv'
    edit(f,("25'h100000","25'h080000"),
         ('cpu_line_valid[cpumem_addr[2:0]] && cpu_line_tag[cpumem_addr[2:0]]==cpumem_addr[19:3]',
          'cpu_cached && cpu_tag==cpumem_addr[19:0]'),
         ('cpu_line_byte[cpumem_addr[2:0]]','cpu_byte'))
    f.write_bytes(('\n'.join(l for l in f.read_text().splitlines() if 'cpu_line_' not in l)+'\n').encode())
    edit(b/'nes_live_joint.sv',('.rom_ready(rom_ready),.rom_request(rom_request)',
                               '.rom_ready(rom_ready && !state_sleep),.rom_request(rom_request)'))
    edit(b/'nes_probe.sv',(".ext_audio('0)",".ext_audio(1'b1)"),("21'h0fffff","21'h07ffff"))
    # The Namco mapper uses paused to select the state bus for its four
    # register words and wave RAM. freeze_clocks is a pixel timing pulse.
    edit(b/'rtl/nes.v',("cart_top multi_mapper (","cart_top multi_mapper (.restore_bank(Savestate_RAMType==7),"),
         ('.paused            (freeze_clocks)', '.paused            (corepause_active_delay)'),
         ("prg_addr==16'h5105","prg_addr[15:13]==3'b110"))
    # Preserve the 1160 SRAM region offsets. Only the low 128 bytes of
    # the 1 KiB mapper area represent the wave RAM. Ignore restore padding.
    edit(b/'rtl/savestates.vhd',('word_index<=35','word_index<=36'),
         ('Save_RAMType <= "110"','Save_RAMType <= "111" when state=palette_byte and writing_core=\'1\' and not palette_word and reset_in=\'0\' else "110"'),
         ("""if palette_word and writing_core='1' then
                        word_data <= bus_out_Dout;
                        subaddr <= resize(word_index(1 downto 0),subaddr'length);""",
          """if (palette_word or mapper_word) and writing_core='1' then
                        word_data <= bus_out_Dout;
                        if palette_word then subaddr <= resize(word_index(1 downto 0),subaddr'length);
                        else subaddr <= (others=>'0'); end if;"""))
    f = b/'cart_nrom.sv'
    head = f.read_text().split('wire [7:0] mapper_byte;')[0]
    body = (REPO/'rtl/nes_namco1099.svh').read_text()
    f.write_bytes((head.replace('module cart_top(', 'module cart_top(input wire restore_bank,')+body).encode())
    edit(f,('// Body of cart_top. The size strap is synchronized while the core is held\n// in reset. Both capacities have equal PRG and CHR lengths.',
            '// Unbanked physical PRG storage contains 64 x 8 KiB. Pattern SRAM uses 256 x 1 KiB.'),
         ('chr[7] && !half_size,chr[6:0]','chr'),
         ("bank[9]<=8'he0;bank[10]<=8'he1;", "bank[9]<=8'he1;bank[10]<=8'he0;"),
         ('predicted[7] && !half_size,predicted[6:0]','predicted'),
         ("wire [4:0] selected=prg_ain[14:13]==3 ? 5'h1f : bank[{2'b11,prg_ain[14:13]}][4:0];",
          "wire [5:0] selected=prg_ain[14:13]==3 ? 6'h3f : bank[{2'b11,prg_ain[14:13]}][5:0];"),
         ("{7'b0,selected[4] && !half_size,selected[3:0]","{6'b0,selected"),
         ('assign chr_allow=0;', "assign chr_allow=1'b1;"),
         ('reg [7:0] wave[0:127];','reg [7:0] wave[0:127];\ninitial for (int i=0;i<128;i++) wave[i]=0;'),
         ('paused ? Savestate_MAPRAMWrEn :', 'paused ? (Savestate_MAPRAMWrEn && ~|Savestate_MAPRAMAddr[9:7]) :'),
         ('assign Savestate_MAPRAMReadData=wave_cpu;', "assign Savestate_MAPRAMReadData=|Savestate_MAPRAMAddr[9:7] ? 8'd0 : wave_cpu;"))
    return b


if __name__=='__main__':
    print(board(sys.argv[1], palette_ram='--parallel-palette' not in sys.argv))
