"""Drive MMC5 CHR selection from the PPU's live sprite fetch window."""
from shutil import copytree
import sys
from prepare_voyage1073 import replace
from prepare_voyage1075 import BASE as FITTED, OUT as PREV

OUT=PREV.parent/'nes-exrom1076'

def prepare(target):
    if target=='board':
        dest=OUT/'board'
        copytree(FITTED/'board',dest,dirs_exist_ok=True)
        # Select the PRG register once, then apply the aligned 16/32 KiB subpage bits.
        cart=dest/'cart_nrom.sv'
        src=cart.read_text()
        start=src.index(' reg [7:0] selected;')
        end=src.index(' wire forced_rom=',start)
        assert src[start:end].count('selected=')==7 and src.count(' reg [7:0] selected;')==1
        cart.write_text(src[:start]+""" wire use_pair=(mode==1 || (mode==2 && !cpu[14]));
 wire [1:0] bank_number={cpu[14] || mode==0,cpu[13] || use_pair || mode==0};
 reg [7:0] chosen;
 always @* case(bank_number)
   0:chosen=bank4;
   1:chosen=bank5;
   2:chosen=bank6;
   3:chosen=bank7;
 endcase
 wire [7:0] selected={chosen[7:2],mode==0 ? cpu[14] : chosen[1],
                      (mode==0 || use_pair) ? cpu[13] : chosen[0]};
"""+src[end:])
        ppu=dest/'rtl/ppu.sv'
        text=ppu.read_text()
        # Export the actual PPU signal to the mapper, including the last fetch at dot 320.
        text=replace(text,'output wire game160_restart_hint,','output wire game160_restart_hint, output wire mapper_sprite_fetch,')
        text=replace(text,'assign sprite_load_en =','assign mapper_sprite_fetch = sprite_load_en;\nassign sprite_load_en =')
        ppu.write_text(text)
        nes=dest/'rtl/nes.v'
        text=replace(nes.read_text(),'wire [13:0] game148_hint_logic;', 'wire mapper_sprite_fetch;\nwire [13:0] game148_hint_logic;')
        text=replace(text,'.game160_restart_hint(game160_restart_hint),','.mapper_sprite_fetch(mapper_sprite_fetch),.game160_restart_hint(game160_restart_hint),')
        nes.write_text(replace(text,'.sprite_window(ppu_cycle>=256 && ppu_cycle<320)', '.sprite_window(mapper_sprite_fetch)'))
    else:
        assert target in ('debug','release')
        dest=OUT/target/'link'
        copytree(PREV/target/'link',dest,dirs_exist_ok=True)
        if target=='debug':
            for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
                p=dest/'src'/name
                text=p.read_text()
                assert '1075' in text
                p.write_text(text.replace('1075','1076'))

if __name__=='__main__':
    prepare(sys.argv[1])
