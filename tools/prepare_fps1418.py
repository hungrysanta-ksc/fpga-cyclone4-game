# SPDX-License-Identifier: MIT
from prepare_fps1417 import OUT as LAST,BASE,RTL as OLD,NAME,TREE,REPO,edit
from prepare_fps1404 import program
import sys,shutil
OUT=LAST.parent/'nes-window1418'
RTL=OUT/'sync'
ARM=OUT/'measured'

def prepare():
    shutil.copytree(OLD/TREE,RTL/TREE)
    f=RTL/TREE/'sink-program.hex'
    data=program(bytes.fromhex(f.read_text()),offset=0x1a70)
    f.write_bytes((data.hex('\n')+'\n').encode())


from prepare_fps1417 import changes as compact

def firmware(folder):
    for mode in ('debug','release'):
        dst=folder/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        s=dst/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                data=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(key+b'1416',key+b'1418')
                assert data!=f.read_bytes()
                f.write_bytes(data)
        edit(s/'nes_checkpoint_gpio.inc',
             ('NES_MX195(nes_board_id) || nes_board_id==0x88);',
              '''NES_MX195(nes_board_id) || nes_board_id==0x88 ||
                       nes_board_id==0x82 || nes_board_id==0x9d || nes_board_id==0xa4 ||
                       nes_board_id==0xad || nes_board_id==0xb0);'''))
        if folder.name!='phase':
            compact('steady',s)
            # Remove the speculative E0 at a map boundary. Every packet
            # still uses checked queue credit and tile receipt validation.
            f=s/'nes_native_sink165.c'
            text=f.read_text()
            a=text.index('  if(!early && !(mask>>32) && count==3')
            b=text.index('  if(!packet(s,(early==1',a)
            f.write_bytes((text[:a]+text[b:]).encode())
        if folder.name in ('common','measured'):
            edit(s/'nes_native_sink165.c',
                 ('if(!final && s->map_next && s->map_next<32', '''/* Let the first BG list reach E9 before another map prefix.
  * Do not advance the row cursor until the packet is actually sent. */
 if(!final && s->map_next && s->plan->bank_history==1 &&
    !s->plan->sent && s->plan->count>1)return true;
 if(!final && s->map_next && s->map_next<32'''))
        if folder.name=='measured' and mode=='debug':diagnostics(s)
        for f in s.glob('nes_*.c'):f.touch()

def diagnostics(s):
    # Reuse the 12 existing diagnostic slots. No permanent log expansion.
    f=s/'nes_native_runtime165.c'
    text=f.read_text()
    def change(start,end,body):
        nonlocal text
        a=text.index(start);b=text.index(end,a)
        text=text[:a]+body+text[b:]
    change(' uint32_t at1374=', ' if(nes_board_id!=0x84){\n  if(opcode==0xd2',""" bool ok=s->transfer(s->ctx,tx,rx,n);
 if(ok && opcode==0xe9 && nes_board_id!=0x84 && !s->plan.sent)
  ptrcache[1863]=nes_cost471_now();
""")
    change('  uint32_t obs[3];','  step_begin915=',"""  if(nes_board_id!=0x84)ptrcache[1863]=ptrcache[1864]=committed950;
""")
    change('   /* Keep all ACKs','   uint32_t *peak=',"""   /* Two boot samples, two consecutive transition frames and seven
    * more at the late transition. Slot 9 holds the remaining maximum. */
   unsigned slot=s->frames==1 ? 10 : s->frames==7 ? 11 :
      last1374-4942u<65 && ptrcache[1861]<7 ? ptrcache[1861]++ :
      last1374-1090u<20 && ptrcache[1862]<2 ? 7+ptrcache[1862]++ : 9;
""")
    change('   if(last1374-4700u','    peak[0]=',"""   if(now-prev>peak[0]){
""")
    change('    window[0]=','   }\n  }\n  nes_budget210_display',"""    window[0]=ptrcache[1863]-committed950;
    window[1]=ptrcache[1864]-committed950;
    window[2]=__builtin_popcountll(s->resident->map_upload);
""")
    f.write_bytes(text.encode())
    edit(s/'nes_plan_service200.c',('#include "nes_plan215.h"','#include "nes_plan215.h"\n#include "nes_frame900.h"\n#include "nes_cost471.h"\nextern uint8_t nes_board_id;'),
         (' p->bulk_pending=false;return true;',""" if(nes_board_id!=0x84)ptrcache[1864]=nes_cost471_now();
 p->bulk_pending=false;return true;"""))

if __name__=='__main__':
    for k in sys.argv[1:]:
        if k=='sync':prepare()
        else:
            assert k in ('phase','common','compact','measured')
            firmware(OUT/k)
