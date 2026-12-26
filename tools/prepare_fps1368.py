# SPDX-License-Identifier: MIT
"""Instrument the 1365 debug build. No changes to board selection or release."""
import shutil,sys
from prepare_boards1311 import PROBES,REPO,edit
BASE=PROBES/'nes-window1365/arm01'
OUT=PROBES/'nes-window1368'

def prepare(trial):
    assert not trial.exists()
    for mode in ('debug','release'):
        link=trial/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        if mode=='release':
            continue
        src=link/'src'
        board=src/'nes_runtime_board165.inc'
        runtime=src/'nes_native_runtime165.c'
        # Same gate for every debug RUN, including the new session after LOAD.
        old=next(line for line in board.read_text().splitlines() if 'native_service165,NULL,' in line)
        edit(board,(old,old.split('NULL,')[0]+'NULL,6000,&work.resident,content_epoch,true);'),
             ('if(nes_board_id==0xa7){','if(nes_board_id!=0x84){'),
             ('sizeof native_runtime165<=sizeof *log900p','sizeof native_runtime165<=3008'))
        # Keep DQ4 movement rows and NROM's 15-20s records intact. Only
        # change instrumentation predicates, never NROM scheduling decisions.
        edit(runtime,('if(nes_board_id==0xa7){','if(nes_board_id!=0x84){',3),
             ('if(nes_board_id==0xa7 && opcode==0xd1','if(nes_board_id!=0x84 && opcode==0xd1'),
             ('if(nes_board_id==0xa7)ptrcache[1859]','if(nes_board_id!=0x84)ptrcache[1859]'),
             ('ptrcache[1856]=now;',"""ptrcache[1856]=now;
   /* 752..1759, one unsigned DWT difference per completed display.
    * Start->first ACK is kept separate from steady-state gaps. */
   if(nes_board_id!=0xa7 && s->frames<=1008)ptrcache[751+s->frames]=now-prev;"""))
        count=0
        for f in [*src.glob('nes_*.c'),board]:
            orig=data=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1365')
                data=data.replace(prefix+b'1365',prefix+b'1368')
            if orig!=data:f.write_bytes(data)
        assert count==7
        for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    prepare(OUT/sys.argv[1])
