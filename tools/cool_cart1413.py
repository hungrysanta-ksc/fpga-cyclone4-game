# SPDX-License-Identifier: MIT
"""NES 2.0 mapper 268.0, 1 MiB PRG, 64 KiB CHR RAM, 8 KiB battery."""
import shutil
import sys
from pathlib import Path
from build_nes_palette1242 import palette

PROBES = Path(__file__).resolve().parents[2] / 'probes'
OUT = PROBES / 'nes-window1413'
MMC3 = PROBES / 'nes-cart1092/route-chrram/inputs'
RAM = PROBES / 'nes-cart1160/fit-gaidenH/inputs'
WORDS = 9826


def edit(path, *pairs):
    old = text = path.read_text()
    for a, b in pairs:
        assert a in text, (path, a)
        text = text.replace(a, b)
    assert text != old
    path.write_bytes(text.encode())


def board(trial='cool02', *, palette_ram=True):
    b = OUT / trial / 'cool'
    shutil.copytree(RAM, b)
    # Keep the 1 MiB loader and external SRAM timing. Use the native MMC3
    # IRQ, A12 filtering, mapper state lanes and access preview interface.
    for f in ('cart_nrom.sv', 'rtl/nes.v', 'rtl/savestates.vhd'):
        shutil.copy2(MMC3 / f, b / f)
    edit(b/'board.qsf', ('NUM_PARALLEL_PROCESSORS 4','NUM_PARALLEL_PROCESSORS 2'))
    # Comparing against the stored line colors avoids routing a second
    # 192-bit palette in parallel with the PPU and the line snapshot.
    if palette_ram:
        palette(b)
    edit(b/'nes_probe.sv', ("64'h8005","64'h2800c"), ("20'h3ffff","20'h0ffff"))
    edit(b/'nes_rom_spi.sv', ("8'hb8,flags","8'hbf,flags"))
    edit(b/'nes_checkpoint_spi.sv', ('WORDS=34529', f'WORDS={WORDS}'),
         ('file_index=stream_addr[16:1]', "file_index={2'd0,stream_addr[14:1]}"))
    edit(b/'rtl/savestates.vhd',
         ('65,97,98,1122,1378,1634','65,97,98,8290,8546,8802'),
         ('word_index : unsigned(11','word_index : unsigned(13'),
         ('1121,1377,1633,2657','8289,8545,8801,9825'),
         ('000014C4', f'{WORDS*2:08X}'),
         ('Save_RAMAddr <= std_logic_vector', '''Save_RAMAddr <= "000100000" & std_logic_vector(word_index(12 downto 0)-to_unsigned(98,13)) & std_logic_vector(subaddr(2 downto 0)) when region=2 else
                   std_logic_vector'''),
         ('word_index(11 downto 2)=to_unsigned(2,10)','word_index(13 downto 2)=to_unsigned(2,12)'),
         ('last_word(region),12','last_word(region),14'),
         ('savestate_address/8192,13','savestate_address/32768,11'),
         ('word_index <= to_unsigned(1,12)','word_index <= to_unsigned(1,14)'))
    # The lower 64 KiB are live. The upper half holds the immutable snapshot.
    edit(b/'nes_checkpoint_memory.sv',
         ("state_address[24:18]==7'h08","state_address[24:16]==9'h20"),
         ("ppumem_addr[21:18]==4'h8","ppumem_addr[21:16]==6'h20"),
         ('[19:0] boot','[17:0] boot'), ('reg [17:0] cursor','reg [15:0] cursor'),
         ('wire [17:0] target=clear_mem ? boot[19:2] : service ? offset : addr;',
          'wire [15:0] target=clear_mem ? boot[17:2] : service ? offset[15:0] : addr[15:0];'),
         ('dirty[0:4095]', 'dirty[0:1023]'), ('[17:6]', '[15:6]'),
         ("1'b1,read_addr", "1'b1,2'd0,read_addr[15:0]"),
         ("1'b1,cursor", "1'b1,2'd0,cursor"), ("1'b0,target", "3'd0,target"),
         ("1'b0,cursor", "3'd0,cursor"), ('low 256 KiB', 'low 64 KiB'))
    f = b/'cart_nrom.sv'
    text = f.read_text()
    # Submapper zero uses the 4 outer registers on the entire $6000 page.
    # Lock freezes ALL registers, including offset 2, until reset or restore.
    # Keep SRAM write permission independent of writes to those registers.
    a = text.index('if (mapper268 && prg_write')
    z = text.index('// For Mapper 47', a)
    text = text[:a] + """if (mapper268 && prg_write && prg_ain[15:13]==3'b011 && !lockout)
            m268_reg[{1'b0,prg_ain[1:0]}] <= prg_din;

        """ + text[z:]
    # Both normal CHR reads and early sprite lookups use the same 6-bit page.
    a = text.index('assign game148_chr_offset=')
    z = text.index('assign use_chr_ain_12',a)
    text = text[:a] + """function automatic [5:0] cool_page(input [5:0] page,input [2:0] slot,
        input invert,input bit0,input bit1);
    begin
        if(gnrom) cool_page={m268_reg[2][2:0],slot};
        else if(weird_mode && slot[2]==invert)
            cool_page=slot[0] ? 6'd0 : {page[5:1],slot[1] ? bit1 : bit0};
        else cool_page=page;
    end
endfunction
wire low0_158=preview158 && prg_ain[0] && bank_select==0 ? prg_din[0] : chr_bank_0_0;
wire low1_158=preview158 && prg_ain[0] && bank_select==1 ? prg_din[0] : chr_bank_1_0;
assign game148_chr_offset={3'd0,cool_page(game148_bank[5:0],game148_hint_logic[12:10],
    invert158,low0_158,low1_158),game148_hint_logic[9:0]};
""" + text[z:]
    a = text.index('assign map268p[24:21]')
    z = text.index('assign m268_chr_ram',a)
    text = text[:a] + """wire clear_fixed=weird_mode && prg_rom_bank_mode && prg_ain[13] && &prgsel[7:1];
wire [6:0] cool_inner=clear_fixed ? 7'd0 : prgsel[6:0];
assign map268p[24:20]=0;
assign map268p[19]=m268_reg[1][6] ? cool_inner[6] : m268_reg[0][2];
assign map268p[18]=m268_reg[1][7] ? m268_reg[0][1] : cool_inner[5];
assign map268p[17]=m268_reg[0][6] ? m268_reg[0][0] : cool_inner[4];
assign map268p[16:13]=gnrom ? {m268_reg[3][3:2],m268_reg[1][1] ? prg_ain[14] : m268_reg[3][1],prg_ain[13]} : cool_inner[3:0];
assign map268c={2'd0,cool_page(chrsel[5:0],chr_ain[12:10],chr_a12_invert,chr_bank_0_0,chr_bank_1_0)};
""" + text[z:]
    text = text.replace("assign m268_chr_ram = {map268c[17:11],1'b1} == m268_reg[4];",
                        "assign m268_chr_ram = 1'b0;")
    text = text.replace("assign ram_a13 = (mapper268 && m268_reg[3][5] && (prg_ain[15:12] == 4'h5)) || ram_a13_195;",
                        "assign ram_a13 = 1'b0;")
    # Power-on pages 0,1,62,63, CHR 0..7. New outer writes can change
    # the fixed vectors independently of the current WRAM permission.
    text = text.replace('{prg_bank_0, prg_bank_1} <= 0;', "{prg_bank_0, prg_bank_1} <= 16'h0001;")
    text = text.replace('{chr_bank_0, chr_bank_1} <= 0;', "{chr_bank_0, chr_bank_1} <= 16'h0001;")
    text = text.replace('chr_bank_4, chr_bank_5} <= 0;', "chr_bank_4, chr_bank_5} <= 32'h04050607;")
    assert "assign m268_chr_ram = 1'b0;" in text and "assign ram_a13 = 1'b0;" in text
    f.write_bytes(text.encode())
    # External CHR has its own port. Keep a single tagged PRG response and
    # the existing CPU sample deadline and address checks.
    f = b/'nes_rom_service.sv'
    edit(f, ('cpu_line_valid[cpumem_addr[2:0]] && cpu_line_tag[cpumem_addr[2:0]]==cpumem_addr[19:3]',
             'cpu_cached && cpu_tag==cpumem_addr[19:0]'),
         ('cpu_line_byte[cpumem_addr[2:0]]', 'cpu_byte'))
    f.write_bytes(b''.join(l for l in f.read_bytes().splitlines(keepends=True) if b'cpu_line_' not in l))
    return b


if __name__ == '__main__':
    print(board(*sys.argv[1:]))
