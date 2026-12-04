"""Apply the retained-ROM slot STOP to the VRC6 board's shared loader."""
from shutil import copytree

from prepare_nes_kirby1023 import edit
from prepare_vrc61079 import OUT as PRIOR

OUT = PRIOR.with_name('nes-vrc61080')


def board(source=PRIOR / 'board', dest=OUT / 'board'):
    copytree(source, dest, dirs_exist_ok=True)
    edit(dest, 'nes_rom_spi.sv',
         ("((command==8'h60)?(arg!=2 && arg!=3):arg!=0)",
          "((command==8'h60)?(arg!=2 && arg!=3):(command==8'h64)?arg>1:arg!=0)"),
         (" wire state_verified=(verified && !(pending && pending_command==0) && !command_stop && !command_begin)",
          """ // A slot STOP keeps only the existing verified, loaded, running image.
 // Both STOP forms still issue the same core/renderer reset. A later write
 // or independent comparison invalidates the retained permission to START.
 wire slot_stop=pending_arg[0] && raw_run && raw_loaded && !boot_fault;
 wire image_write=pending && (pending_command==0 || pending_command==1);
 wire state_verified=(verified && !image_write && (!command_stop || slot_stop) && !command_begin)"""))
    return dest


if __name__ == '__main__':
    board()
