"""Wait for a valid SH2 boot-hold reply before the first state command."""
from shutil import copytree
from prepare_sh21082 import OUT, BASE
from prepare_nes_kirby1023 import edit


def prepare(mode):
    dest = OUT / mode / 'link'
    copytree(BASE / mode / 'link', dest, dirs_exist_ok=True)
    src = dest / 'src'
    # Board 0x86 (SXROM) and 0x8e (SH2) share the held-boot handshake.
    # The mask clears only the one bit that distinguishes these two IDs.
    edit(src, 'nes_checkpoint_gpio.inc',
         ('nes_board_id==0x86 && !nes_sxrom_boot_ready',
          '(nes_board_id & 0xf7)==0x86 && !nes_sxrom_boot_ready'))
    if mode == 'debug':
        for name in ('nes_checkpoint112.c', 'nes_menu_diagnostic.c'):
            edit(src, name, ('debug1081', 'debug1082'))
        edit(src, 'nes_checkpoint112.c', ('DEBUG1081', 'DEBUG1082'))
        edit(src, 'nes_budget210.c', ('edition=1081', 'edition=1082'))
        # rt/rx/video survive a failed restore, before native_session is entered.
        # Record the stage in rx even when the FPGA cannot reply to another query.
        edit(src, 'nes_checkpoint_gpio.inc',
             ('    if(slot)return nes_state_pause(checkpoint_exchange,NULL,NULL) &&\n'
              '                   nes_menu_state_io(slot,true)==NES_SAVE_OK && nes_menu_state_resume();',
              '''    if(slot){
        native_runtime165.receiver_error=41;
        if(!nes_state_pause(checkpoint_exchange,NULL,NULL))return false;
        native_runtime165.receiver_error=42;
        if(nes_menu_state_io(slot,true)!=NES_SAVE_OK)return false;
        native_runtime165.receiver_error=43;
        return nes_menu_state_resume();
    }'''))
    (src / 'nes_h1_stm32.c').touch()


if __name__ == '__main__':
    for variant in ('debug', 'release'):
        prepare(variant)
