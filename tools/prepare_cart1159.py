"""Route explicitly volatile 512 KiB MMC1 cartridges to the existing SU board."""
from prepare_cart1158 import OUT as PRIOR,copytree,edit
from play_cart1159 import OUT
BOARD=OUT/'su'
def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    for f in (link/'src').glob('nes_*.c'):
        f.write_bytes(f.read_bytes().replace(b'debug1158',b'debug1159').replace(b'DEBUG1158',b'DEBUG1159').replace(b'edition=1158',b'edition=1159'))
        f.touch()

    edit(link/'src/nes_cartridge_header.h',
         (' if(c->prg_size==524288) {',""" if(c->prg_size==524288) {
  if(c->format==NES_20 && c->mapper==1 && !c->submapper && c->wiring<=1 &&
     !c->chr_size && c->work_ram==7 && c->pattern_ram==7)return 0x8f;"""))
    edit(link/'src/nes_mmc479.h',
         ('(!nes_cart_battery && (nes_board_id==0x9f', '(!nes_cart_battery && (nes_board_id==0x8f || nes_board_id==0x9f'))
    if mode=='debug':
        edit(link/'src/nes_runtime_board165.inc',('buf[1]=1158;', 'buf[1]=1159;'))
if __name__=='__main__':
    copytree(PRIOR.with_name("nes-cart1136")/"su",BOARD,dirs_exist_ok=True)
    for mode in ('debug','release'):arm(mode)
