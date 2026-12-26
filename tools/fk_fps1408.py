# SPDX-License-Identifier: MIT
"""FK23 normal MMC3 layout, 2x8 KiB PRG and first 8 KiB writable CHR."""
import shutil
from play_fps1408 import OUT,edit
def fk(b):
    base=OUT.parent/'nes-window1351/trial01/m5w'
    shutil.copytree(OUT.parent/'nes-cart1092/route-192/inputs',b)
    # The former 4-bit WRAM enable/protect fields form an exact save of $A001.
    f=b/'cart_nrom.sv'
    s=f.read_text()
    s=s.replace("{{4{prg_din[7]}},{4{prg_din[6]}}, prg_din[5:4]}","{prg_din, prg_din[5:4]}")
    s=s[:s.index('assign ram_a13 =')] + """wire fk_dual=ram_enable[1];
assign ram_a13=fk_dual && (ram_protect[0] ^ !prg_ain[13]);
assign prg_is_ram = (fk_dual && prg_ain>=16'h4020 && prg_ain<16'h8000) ||
                    (!fk_dual && prg_ain[15:13]==3 && ram_enable[3] && (!ram_enable[2] || !prg_write));
""" + s[s.index('assign prg_allow = prg_ain[15]'):]
    s=s.replace("chrsel[7:2]==6'b000010","chrsel[7:3]==0 && ram_enable[1] && ram_protect[2]")
    s=s.replace("mirroring <= flags[14];","mirroring <= 1'b1;")
    # Honor the optional CIRAM single-screen mode and preserve it in the unused high bit.
    s=s.replace("if (!mapper208) mirroring <= !prg_din[0];","if (!mapper208) begin mirroring <= !prg_din[0]; fk_single<=prg_din[1];end")
    s=s.replace("reg [3:0] ram_enable, ram_protect;","reg [3:0] ram_enable, ram_protect;\nreg fk_single;")
    s=s.replace("ram_enable <= 0;","ram_enable <= 0; fk_single<=0;").replace("ram_enable <= SaveStateBus_Din[34:31];","ram_enable <= SaveStateBus_Din[34:31]; fk_single<=SaveStateBus_Din[63];")
    s=s.replace("assign SS_MAP1_BACK[   63] = 1'b0;","assign SS_MAP1_BACK[   63] = fk_single;")
    s=s.replace('assign vram_a10 = TxSROM', 'assign vram_a10 = (fk_single && ram_enable[1] && ram_protect[3]) ? !mirroring : TxSROM',1)
    assert 'wire fk_dual' in s
    f.write_text(s)
    # Use the external pattern mirror. Only the first 8 KiB in each half are wired.
    shutil.copy2(base/'nes_chr_snapshot.sv',b)
    s=(base/'nes_checkpoint_memory.sv').read_text()
    s=s.replace("ppumem_addr[21:18]==4'h8","ppumem_addr[21:13]==9'h100").replace("state_address[24:18]==7'h08","state_address[24:13]==12'h100")
    s=s.replace('reg [19:0] boot','reg [14:0] boot').replace('input wire [19:0] boot','input wire [14:0] boot')
    s=s.replace('reg [17:0] cursor','reg [12:0] cursor').replace('wire [17:0] target=clear_mem ? boot[19:2] : service ? offset : addr;', 'wire [12:0] target=clear_mem ? boot[14:2] : service ? offset[12:0] : addr[12:0];')
    s=s.replace('dirty[0:4095]','dirty[0:127]').replace('[17:6]','[12:6]').replace("1'b1,read_addr","1'b1,5'd0,read_addr[12:0]").replace("1'b1,cursor","1'b1,5'd0,cursor").replace("1'b0,target","6'd0,target").replace("1'b0,cursor","6'd0,cursor").replace('low 256 KiB','low 8 KiB')
    (b/'nes_checkpoint_memory.sv').write_text(s)
    f=b/'nes_live_joint.sv'
    s=f.read_text()
    m=(base/f.name).read_text()
    s=s[:s.index('wire [12:0] scan_addr')]+m[m.index('wire held,stable,invalid;'):m.index('wire [2:0] native_patch_count181')]+s[s.index('wire [2:0] native_patch_count181'):]
    f.write_text(s.replace('wire [12:0] bat_addr','wire [13:0] bat_addr'))
    for f in [f,b/'nes_rom_service.sv']:
        f.write_text(f.read_text().replace("[21:12]==10'h202","[21:13]==9'h100"))
    edit(b/'nes_source_tile192.sv',("chr_addr[17:12]==6'h2","chr_addr[17:13]==0"))
    edit(b/'nes_rom_spi.sv',("8'h88,flags","8'hbd,flags",2))
    edit(b/'nes_checkpoint_spi.sv',('WORDS=2146','WORDS=3682'),('index<8192','index<16384'),('bat_addr<=index[12:0]','bat_addr<=index[13:0]'),('[12:0] bat_addr','[13:0] bat_addr'),("3'b0,bat_addr","2'b0,bat_addr"))
    edit(b/'rtl/savestates.vhd',('609, 865, 1121, 2145','1121, 1377, 1633, 3681'),('000010C4','00001CC4'),
         ('Save_RAMAddr <= std_logic_vector(to_unsigned(region_base',"""Save_RAMAddr <= "00011110000" & std_logic_vector(word_index(10 downto 0)-to_unsigned(1634,11)) & std_logic_vector(subaddr(2 downto 0)) when region=5 else
                   std_logic_vector(to_unsigned(region_base"""))

    # A tagged demand latch already exists. CPU RDY keeps the sample until a hit.
    f=b/'nes_rom_service.sv'
    s=f.read_text()
    s=s.replace('cpu_line_valid[cpumem_addr[2:0]] && cpu_line_tag[cpumem_addr[2:0]]==cpumem_addr[18:3]','cpu_cached && cpu_tag==cpumem_addr[18:0]').replace('cpu_line_byte[cpumem_addr[2:0]]','cpu_byte')
    f.write_text('\n'.join(l for l in s.split('\n') if 'cpu_line_' not in l))
