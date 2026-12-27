# SPDX-License-Identifier: MIT
"""Look ahead in the existing ARM staging buffer, not in FPGA plan memory."""
from prepare_fps1418 import ARM as BASE, OUT as LAST, NAME, TREE, RTL, REPO
import sys, shutil
OUT=LAST.parent/'nes-window1419'
ARM=OUT/'gaps'

def build(key):
    for mode in ('debug','release'):
        dst=OUT/key/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        s=dst/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                data=f.read_bytes()
                for tag in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(tag+b'1418',tag+b'1419')
                assert data!=f.read_bytes()
                f.write_bytes(data)
        f=s/'nes_plan_service200.c'
        text=f.read_text()
        a=text.index(' if(p->count>=15 && !p->obj_start')
        b=text.index(' if(p->bytes+n>240',a)
        # Warm compact BG and existing compact OBJ runs can
        # wait. No zero, extended form or sprite is split as a 7B record.
        text=text[:a]+""" if(p->count>=15){
  unsigned step=p->obj_start?7:8;
  if(p->count==29 || encoded[0]!=(step==7?0x80:0x81)){
   unsigned keep=p->count-15,cut=15*step;
   uint8_t *records=p->buffer+4;
   uint8_t saved[4];
   memcpy(saved,records+cut,4);
   p->count=15;p->bytes=cut;
   if(!flush(p))return false;
   memcpy(records+cut,saved,4);
   memmove(records,records+cut,keep*step);
   p->count=keep;p->bytes=keep*step;
   if(step==7)p->obj_start=p->bytes;
  }
 }
"""+text[b:]
        # A retained nonzero obj_start marks compact BG, optionally after ZERO.
        text=text.replace("p->count==15 && p->sent && p->bank_history==1 && p->bytes==15*7 && q->kind==0",
                          "p->sent && p->bank_history==1 && p->bytes==p->count*7 && q->kind==0")
        if key=='gaps':
            # Include the first zero-prefixed batch only if its sorted slots
            # already have a hole. ZERO is 3 B and stays first.
            text=text.replace("cut=15*step;", "cut=15*step-(p->buffer[4]==0x82?4:0);")
            text=text.replace("p->sent && p->bank_history==1 && p->bytes==p->count*7 && q->kind==0 && p->buffer[4]==0x80",
                """p->bank_history==1 && q->kind==0 && (
    (p->bytes==p->count*7 && p->buffer[4]==0x80) ||
    (p->bytes+4==p->count*7 && p->buffer[4]==0x82 &&
     (p->count>15 || (unsigned)(p->buffer[p->bytes]|p->buffer[p->bytes+1]<<8)>=p->count)))""")
        assert text.count('p->count==29 || encoded[0]')==1
        assert ('p->sent && p->bank_history==1 && p->bytes==p->count*7' in text)==(key=='sorted')
        assert ('cut=15*step-(p->buffer[4]==0x82?4:0);' in text)==(key=='gaps')
        f.write_bytes(text.encode())
        for item in s.glob('nes_*.c'):item.touch()

if __name__=='__main__':
    for key in sys.argv[1:]:
        assert key in ('sorted','gaps')
        build(key)
