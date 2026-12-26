# SPDX-License-Identifier: MIT
"""Release a held cold core on the phase marker of the selected consumer."""
from prepare_fps1404 import OUT,PREVIOUS,edit,sys,shutil

def prepare(root):
    assert root.name=='phase'
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(PREVIOUS/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1403',key+b'1404')
                assert d!=f.read_bytes()
                f.write_bytes(d)
            # A dedicated first sample survives a later 0..10 s peak.
            edit(s/'nes_native_runtime165.c',
                ('unsigned slot=(last1374>>7)==43 ?', 'unsigned slot=s->frames==1 ? 10 : (last1374>>7)==43 ?'))
        # Select the capability by the installed image. Preserve immediate
        # checkpoint RESUME, diagnostic boots and all other board paths.
        edit(s/'nes_boot214.inc',
            ('#include "nes_boot214.h"', '''#include "nes_boot214.h"
extern bool nes_menu_state_resume(void);
static bool rendezvous1404;'''),
            ('  if(nes_run136.screen_stage==3){', '''  /* A single RESUME, with the normal status, fault and CRC checks.
   * Stage 41 stays visible through decompression. Older consumers can
   * still boot at stage 3. Never resume after a copy failure. */
  if(rendezvous1404 && (nes_run136.screen_stage==0x41 || nes_run136.screen_stage==3)){
   rendezvous1404=false;
   if(!nes_menu_state_resume()){nes_boot214.reason=NES_BOOT214_SERVICE;break;}
  }
  if(nes_run136.screen_stage==3){'''))
        edit(s/'nes_run136.inc',(' bool battery_ok=', ''' rendezvous1404=false;
 bool battery_ok=''' ))
        f=s/'nes_checkpoint_gpio.inc'
        end=f.read_bytes().decode()
        i=end.rindex('    return nes_menu_state_resume();')
        edit(f,(end[i:],'''    /* Save reads and trainer checks still finish under RESET. */
    rendezvous1404=!nes_boot_probe798 && (NES_MX195(nes_board_id) || nes_board_id==0x88);
    return rendezvous1404 || nes_menu_state_resume();
}
'''))
        # UART labels only, keeping format arguments and SD paths.
        edit(s/'memory.c',
             ('Checking if ok to reconfigure...', 'FPGA check'),
             ('reconfigure FPGA with %s...', 'FPGA %s'),
             ('clearing echo buffer %04x-%04x...', 'echo %04x-%04x'),
             ('%s not found, trying to load and migrate %s...', '%s missing, migrate %s'),
             ('migrate_and_load_sram: could not open %s','SRM migrate open %s'),
             ('load_sram: could not open %s, res=%d', 'SRAM open %s err%d'))
        (s/'memory.c').touch()
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':prepare(OUT/sys.argv[1])
