"""Preserve the source file and save key. Resolve one conflicting legacy layout."""
from play_cart1130 import BOARD,OUT,PRIOR
from prepare_cart1129 import edit,copytree,copyfile

def board():
    copytree(BOARD/'m3',OUT/'m3',dirs_exist_ok=True)
    for test in ('loader','registers'):
        f=test+'-m3-vsim.log'
        copyfile(BOARD/f,OUT/f)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',(' if(c->mapper==3 && c->submapper<=2',""" /* Legacy NROM cannot address 16 KiB of CHR. Candidate only.
  * Both preload paths must identify the complete file before BEGIN. */
 if(!c->mapper && c->format==NES_INES && !c->diskdude && !c->wiring &&
    !c->work_ram && c->prg_size==32768 && c->chr_size==16384)return 0x81;
 if(c->mapper==3 && c->submapper<=2"""))
    file,crc,fail=('nes_h1_stm32.c','expected_crc','cleanup') if mode=='debug' else ('nes_retail_preload1054.inc','~crc','closed')
    needle=f' if(nes_board_id==0x81 && {crc}==0x6118313fu)nes_nr_vertical=1;'
    edit(s/file,(needle,f""" if(nes_board_id==0x81 && header[6]==0 && !header[7]){{
  if({crc}!=0xd6aa21b6u){{r->result=NES_MCU_LOAD_HEADER;goto {fail};}}
  nes_nr_vertical=1;
 }}
{needle}"""))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1129',b'debug1130').replace(b'DEBUG1129',b'DEBUG1130').replace(b'edition=1129',b'edition=1130'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
