# SPDX-License-Identifier: MIT
from play_fps1408 import OUT,REPO,edit
import shutil,sys
P=OUT.parent

def board(name,run):
    b=OUT/run/name
    if name=='b153':
        shutil.copytree(P/'nes-cart1092/route-chrram/inputs',b)
        f=b/'cart_nrom.sv'
        f.write_text(f.read_text().split('wire [18:0] game148_chr_offset;')[0]+(REPO/'tools/b153_fps1408.sv').read_text())
        # The blank battery image is erased (FF). Existing slot 0 and full
        # checkpoints are written after the scrub, before CPU release.
        edit(b/'nes_checkpoint_memory.sv',('value=ppu ? ppu_data : cpu_data;', "value=ppu ? ppu_data : (i==PRG && clear_mem ? 8'hff : cpu_data);"))
        edit(b/'nes_rom_spi.sv',("8'h7d,flags","8'hba,flags",2))
        edit(b/'rtl/nes.v',("assign tap_mapper_change=cart_ce && prg_write && (prg_addr[15:13]==3'b100 || prg_addr[15:13]==3'b101);","assign tap_mapper_change=1'b0;"))
    elif name in ['m5j','m5a']:
        pair=name=='m5j'
        shutil.copytree(P/('nes-window1351/trial01/m5w' if pair else 'nes-window1360/trial02/x5u'),b)
        # Fixed wiring. Preserve the single BEGIN bound latch, remove the cross-clock selector.
        x='mw' if pair else 'mz'
        f=b/'nes_rom_spi.sv'
        import re
        s=f.read_text()
        s=re.sub(r'wire \[7:0\] '+x+'_id=.*;',f"wire [7:0] {x}_id=8'h"+('bb;' if pair else 'bc;'),s)
        s=re.sub('if\\(reset\\)begin '+x+'_.*?'+x+'_bound<=0;', 'if(reset)begin '+x+'_bound<=0;',s)
        s='\n'.join(line for line in s.split('\n') if not ('pending_command==0 && !'+x+'_bound)' in line))
        s=s.replace("(arg & 8'hfa)","arg").replace("(arg & 8'hba)","arg")
        s=s.replace('output reg mw_small,load_begin',"output wire mw_small,output reg load_begin").replace('output reg mz_ext,mz_small,load_begin','output wire mz_ext,mz_small,output reg load_begin')
        s=s.replace(' wire [7:0] '+x+'_id=',(" assign mw_small=0;" if pair else " assign mz_ext=1;assign mz_small=0;")+'\n wire [7:0] '+x+'_id=')
        f.write_text(s)
        f=b/'nes_live_joint.sv'
        f.write_text('\n'.join((' wire mw_small=0;' if pair else ' wire mz_ext=1,mz_small=0;') if 'reg ' in l and x+'_meta' in l else l for l in f.read_text().split('\n') if not ('always' in l and x+'_meta' in l)))
        f=b/'board.sdc'
        f.write_text('\n'.join(l for l in f.read_text().split('\n') if x+'_meta' not in l and '|ext_meta' not in l))
        if pair:
            edit(b/'cart_nrom.sv',('wbank<=prg_din[0]','wbank<=prg_din[2]'),('assign chr={pattern_page,chr_ain_orig[9:0]};',"assign chr={5'd0,chr_ain_orig[12:0]};"))
            edit(b/'nes_checkpoint_spi.sv',("(mw_small ? 26'd69058 : 26'd71106)","26'd7618"))
            edit(b/'rtl/savestates.vhd',('32992,33248,33504,35552','1248,1504,1760,3808'),('000115C2','00001DC2',2),('737,11','1761,11'))
            # This profile has a single 8 KiB pattern bank. It never uses the
            # m5w high CHR banks, including during checkpoint replay.
            f=b/'cart_nrom.sv'
            s=f.read_text().replace('?pattern_page:',"?8'd0:")
            f.write_text('\n'.join(l for l in s.split('\n') if 'pages' not in l and 'page_index=' not in l))
            f=b/'nes_checkpoint_memory.sv'
            s=f.read_text().replace('reg [19:0] boot','reg [14:0] boot').replace('input wire [19:0] boot','input wire [14:0] boot')
            s=s.replace('reg [17:0] cursor','reg [12:0] cursor').replace('wire [17:0] target=clear_mem ? boot[19:2] : service ? offset : addr;', 'wire [12:0] target=clear_mem ? boot[14:2] : service ? offset[12:0] : addr[12:0];')
            s=s.replace('dirty[0:4095]','dirty[0:127]').replace('[17:6]','[12:6]').replace("1'b1,read_addr","1'b1,5'd0,read_addr[12:0]").replace("1'b1,cursor","1'b1,5'd0,cursor").replace("1'b0,target","6'd0,target").replace("1'b0,cursor","6'd0,cursor").replace('low 256 KiB','low 8 KiB')
            f.write_text(s)
            # Dedicated CHR SRAM keeps the physical PRG reader uncontended.
            f=b/'nes_rom_service.sv'
            s=f.read_text().replace('cpu_line_valid[cpumem_addr[2:0]] && cpu_line_tag[cpumem_addr[2:0]]==cpumem_addr[19:3]','cpu_cached && cpu_tag==cpumem_addr[19:0]').replace('cpu_line_byte[cpumem_addr[2:0]]','cpu_byte')
            f.write_text('\n'.join(l for l in s.split('\n') if 'cpu_line_' not in l))
        else:
            for suffix in ['rom_loader','rom_boot','source_epoch207']:
                edit(b/('nes_'+suffix+'.sv'),("short_prg ? 22'h180000 : 22'h200000","22'h180000"))
            edit(b/'nes_rom_loader.sv',("short_prg ? 4'hb : 4'hf","4'hb"))
            edit(b/'cart_nrom.sv',('(chr&chr_mask)',"({1'b0,chr[18:0]})"),('(prediction&chr_mask)',"({1'b0,prediction[18:0]})"))
    elif name=='bnd':
        shutil.copytree(P/'nes-window1357/trial01/bnd',b)
        # All CHR reads use the same physical row port. Wait before the
        # sample even outside the sprite preview (split/blank transitions).
        edit(b/'rtl/nes.v',("ppumem_addr[21:18]==4'h8 &&\n   sprite_preview699 && !cycle[0];","ppumem_addr[21:18]==4'h8;"))
    elif name=='fk':
        from fk_fps1408 import fk
        fk(b)
    else:raise KeyError(name)

if __name__=='__main__':board(*sys.argv[1:])
