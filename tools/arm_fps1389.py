# SPDX-License-Identifier: MIT
"""Pace empty foreground polls, batch receives and reuse verified OAM tails."""
from prepare_fps1389 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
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
                    d=d.replace(key+b'1388',key+b'1389')
                assert d!=f.read_bytes()
                f.write_bytes(d)
            edit(s/'snes.c',
                 ('periodic save (sram contents keep changing or previous save failed)','periodic save (changed/retry)'),
                 ('Calculating rom hash for: base=%06lx, size=%ld','hash %06lx +%ld'),
                 ('Rom hash match: base=%lx size=%lx','match %lx +%lx'),
                 ('crc=%lx crc_valid=%d sram_valid=%d diffcount=%ld samecount=%ld, didnotsave=%ld','crc=%lx ok=%d ram=%d diff=%ld same=%ld unsaved=%ld'))
        edit(s/'nes_native165.c',('nes_native165_reset(s);s->next_token=tok;', '''/* Each geometry lane is filled to its validated count before use.
   * Reset the directory, usage and control tail. Physical tags are written
   * on insertion. Cold startup, STOP and abort keep their full reset. */
  memset((uint8_t *)s+offsetof(struct nes_native165,usage),0,sizeof(*s)-offsetof(struct nes_native165,usage));
  s->next_token=tok;'''))
        edit(s/'nes_native_runtime165.c',
             ('for(unsigned i=0;i<2;i++){','for(unsigned i=0;i<6;i++){'),
             ('''   /* After a confirmed POP use the second poll for the next block
    * as well. Never consume COMPLETE, WAIT_ABORT or COMMITTED here. */''','''   /* Empty foreground D0 only. No delay on any D1 or D2 receipt,
    * output credit or display ACK. Preserve deadline and STOP service. */
   if(r->state==NES_NATIVE165_IDLE){
    if(nes_cost471_available){
     uint32_t mark=nes_cost471_now();
     do{if(!guard(s))return false;}while(nes_cost471_now()-mark<84u*40u);
    }
    break;
   }'''))
        edit(s/'nes_native_sink165.c',
             ('count=fixed?palette_sizes[piece++]:section==4?', '''/* Short word fills cost more to expand on 65816 than a
   * literal DMA. Keep long repeated fills and the pending tile schedule.
   * Otherwise consolidate a whole palette into three checked heads. */
  count=fixed?palette_sizes[piece++]:section==3 && (at || repeat_bytes(b,n)<=240)?(count>240?240:count):section==4?'''),
             ('bool reuse=same&&p->objects<=112/4&&','''/* The comparison includes every one of the 432 tail bytes,
  * including high attributes. Both target receipts are still required. */
 bool reuse=same&&(p->objects<=112/4 || r->writes<=16)&&'''))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
