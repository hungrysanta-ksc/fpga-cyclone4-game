"""Keep the MMC5-512 loader and its frame admission guard in agreement."""
from play_cart1151 import OUT as PRIOR
from prepare_cart1129 import copytree,edit
OUT=PRIOR.with_name('nes-cart1152')

def board():
    b=OUT/'m5s'
    copytree(PRIOR/'m5s',b,dirs_exist_ok=True)
    edit(b/'nes_source_epoch207.sv',("loaded_bytes!=21'h100000","loaded_bytes!=21'h080000"),
         ("// This loader accepts exactly256KiB PRG+128KiB CHR-ROM, including its32KiB",
          "// This board loads 512 KiB PRG. CHR RAM is not part of the loaded image."),
         (" // mirror mode. A future CHR-RAM loader must change this admission contract.\n",""))
    for unit,needle in [('nes_rom_loader',"total=21'h080000"),('nes_rom_boot',"check_address < 21'h080000"),
                        ('nes_rom_service',"cpumem_addr<25'h080000"),('nes_source_epoch207',"loaded_bytes!=21'h080000")]:
        assert needle in (b/(unit+'.sv')).read_text(),unit

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    for f in (link/'src').glob('nes_*.c'):
        data=f.read_bytes()
        updated=data.replace(b'debug1151',b'debug1152').replace(b'DEBUG1151',b'DEBUG1152').replace(b'edition=1151',b'edition=1152')
        if data!=updated:f.write_bytes(updated)
        f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
