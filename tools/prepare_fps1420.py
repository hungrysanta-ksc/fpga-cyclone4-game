# SPDX-License-Identifier: MIT
"""Rebuild ARM variants over exactly the selected 1419 images."""
from prepare_fps1419 import ARM as BASE, OUT as LAST, NAME, TREE, RTL, REPO
from telemetry_fps1420 import apply
import sys,shutil
OUT=LAST.parent/'nes-window1420'
ARM=OUT/'fixed'

def replace(f,a,b):
    data=f.read_text()
    assert data.count(a)==1,a
    f.write_bytes(data.replace(a,b).encode())

def build(key,mode):
    dst=OUT/key/mode/'link'
    shutil.copytree(BASE/mode/'link',dst)
    s=dst/'src'
    if mode=='debug':
        for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
            f=s/name
            data=f.read_bytes()
            for tag in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                data=data.replace(tag+b'1419',tag+b'1420')
            assert data!=f.read_bytes()
            f.write_bytes(data)
        apply(s)
    sink=s/'nes_native_sink165.c'
    plan=s/'nes_plan_service200.c'
    if key in ('tail','combo'):
        replace(sink,'''if(different1393(b+112,b+116,396))
  return span(s,4,0,b,544);
 return packet(s,2,4,0,b,112)&&packet_wire(s,8,4,112,b+112,4,400)''',
        '''unsigned head=different1393(b+112,b+116,396)?240:112;
 if(head==240 && different1393(b+240,b+244,268))
  return span(s,4,0,b,544);
 return packet(s,2,4,0,b,head)&&packet_wire(s,8,4,head,b+head,4,512-head)''')
    if key in ('pair','combo'):
        replace(sink,'bool pairable=early!=1 && s->plan && s->plan->bank_history==2 &&',
                     'bool pairable=early!=1 && s->plan && s->plan->bank_history &&')
    if key in ('priority','combo'):
        replace(plan,'if((mode==NES_MAP553 || mode==NES_ORDINARY553) && p->bulk_pending &&',
           '''if((mode==NES_MAP553 || (mode==NES_ORDINARY553 &&
      (p->bank_history!=1 || p->sink->map_next))) && p->bulk_pending &&''')
    if key in ('zero','fixed'):
        if key=='fixed':
            # Only kind 2 can occupy BG slot 0. Its sentinel 0xfffe
            # aliases CHR group 63 but contains no pattern RAM bytes.
            replace(s/'nes_resident211.c', 'if(changed)invalidate_page(s,i,s->bg[i],changed);','if(i && changed)invalidate_page(s,i,s->bg[i],changed);')
        replace(s/'nes_resident211.c',' set(s->dirty,index);s->writes++;return slot;', ''' set(s->dirty,index);s->writes++;return slot; /* pending until display */''')
        replace(s/'nes_native_runtime165.c',' bool ok=nes_plan200_emit(&s->plan,q);',
        ''' /* Keep at least one request per generation. The previous clean
  * zero in the inactive bank is valid only after verified display. */
 if(s->plan.bank_history==1 && s->plan.count==1 && s->plan.buffer[4]==0x82 &&
    (s->resident->resident[bank][0]&1)){
  s->plan.count=s->plan.bytes=s->plan.obj_start=0;
  s->resident->dirty[0]&=~1u;
  s->resident->writes--;
  s->resident->hits++;
 }
 bool ok=nes_plan200_emit(&s->plan,q);''')
    for f in s.glob('nes_*.c'): f.touch()

if __name__=='__main__':
    for k in sys.argv[1:]:
        name,mode=k.split('/')
        assert name in ('zero','fixed','priority','combo','pair','tail')
        assert mode in ('debug','release')
        build(name,mode)
