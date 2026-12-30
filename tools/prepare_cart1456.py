# SPDX-License-Identifier: MIT
"""Build the two 1456 profiles on top of the verified 1455 sources."""
from shutil import copytree
from prepare_boards1311 import edit
from prepare_cart1455 import ARM as BASE, OUT as PRIOR, MODES, GAMES, rom

OUT=PRIOR.parent/'nes-window1456'
ARM=OUT/'candidate'


def prepare(mode):
    link=ARM/mode/'link'
    copytree(BASE/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    # On short MXR the resumed field can immediately write CHR RAM.
    # Hold the fully restored core through the receiver copy and RAM clear.
    # Never reissue START, PAUSE, a data write or RESUME on an ambiguous reply.
    cp=src/'nes_checkpoint_gpio.inc'
    body=cp.read_text()
    a=body.index('    if(slot)')
    b=body.index('    int result=nes_no_battery()',a)
    assert all(body[a:b].count(v)==1 for v in ('nes_state_pause','nes_menu_state_io','nes_menu_state_resume'))
    def mark(n):
        return f'native_runtime165.receiver_error={n};' if mode=='debug' else ''
    block=f"""    if(slot){{
        bool sync1456=nes_board_id==0x9f && nes_prg_bytes==262144 && !nes_boot_probe798;
        if(sync1456){{
            {mark(40)}
            if(!nes_sxrom_boot_ready(checkpoint_exchange))return false;
        }}
        {mark(41)}
        if(!nes_state_pause(checkpoint_exchange,NULL,NULL))return false;
        {mark(42)}
        if(nes_menu_state_io(slot,true)!=NES_SAVE_OK)return false;
        {mark(43)}
        if(sync1456){{rendezvous1404=2;return true;}}
        return nes_menu_state_resume();
    }}
"""
    cp.write_bytes((body[:a]+block+body[b:]).encode())
    edit(src/'nes_boot214.inc',
         ('static bool rendezvous1404;', 'static uint8_t rendezvous1404;'),
         ('if(rendezvous1404 && (nes_run136.screen_stage==0x41 || nes_run136.screen_stage==3)){',
          '''/* 1: normal boot. 2: restored state waits for the final READY. */
  if((rendezvous1404==1 && nes_run136.screen_stage==0x41) ||
     (rendezvous1404 && nes_run136.screen_stage==3)){'''))
    if mode=='debug':
        for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/name,('1455','1456',n))
    for path in src.glob('nes_*.c'):path.touch()


if __name__=='__main__':
    for mode in MODES:prepare(mode)
