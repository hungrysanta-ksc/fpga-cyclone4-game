# SPDX-License-Identifier: MIT
"""Service ready input blocks together within existing SPI and retirement bounds."""
from prepare_fps1379 import OUT,BASE,edit,shutil,sys

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1378',key+b'1379')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        edit(s/'nes_native_runtime165.c',
            ('if(r->state!=NES_NATIVE165_IDLE)break;', '''/* After a confirmed POP use the second poll for the next block
    * as well. Never consume COMPLETE, WAIT_ABORT or COMMITTED here. */
   if(r->state>NES_NATIVE165_RECEIVING)break;'''),
            ('s->prefetch_left<=23 ||','(s->prefetch_left<=23 && (s->prefetch_left&3)==3) ||'),
            ('one per E0, up to the 40-block input limit.', 'up to four per E0, within the 40-block input limit.'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
