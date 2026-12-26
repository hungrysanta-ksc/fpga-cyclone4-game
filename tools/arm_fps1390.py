# SPDX-License-Identifier: MIT
"""Independent input, palette and OAM switches for the shared ARM path."""
from prepare_fps1390 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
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
                    d=d.replace(key+b'1388',key+b'1390')
                assert d!=f.read_bytes()
                f.write_bytes(d)
            edit(s/'snes.c',
                 ('periodic save (sram contents keep changing or previous save failed)','periodic save (changed/retry)'),
                 ('Calculating rom hash for: base=%06lx, size=%ld','hash %06lx +%ld'),
                 ('Rom hash match: base=%lx size=%lx','match %lx +%lx'),
                 ('crc=%lx crc_valid=%d sram_valid=%d diffcount=%ld samecount=%ld, didnotsave=%ld','crc=%lx ok=%d ram=%d diff=%ld same=%ld unsaved=%ld'))
        if root.name not in ('palette','oam'):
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
        if root.name in ('arm04','arm05'):
            # Scan the identical word prefix once. Later chunks are literal.
            edit(s/'nes_native_sink165.c',
                 ('count=fixed?palette_sizes[piece++]:section==4?', '''if(section==3 && !fixed){
   unsigned run=at?0:repeat_bytes(b,n);
   count=run>240?run:count>240?240:count;
  }else count=fixed?palette_sizes[piece++]:section==4?'''))
        elif root.name not in ('rx','oam'):
            edit(s/'nes_native_sink165.c',
                 ('count=fixed?palette_sizes[piece++]:section==4?', '''/* Short word fills cost more to expand on 65816 than a
       * literal DMA. Keep long repeated fills and the pending tile schedule.
       * Otherwise consolidate a whole palette into three checked heads. */
      count=fixed?palette_sizes[piece++]:section==3 && (at || repeat_bytes(b,n)<=240)?(count>240?240:count):section==4?'''))
        if root.name=='oam':
            edit(s/'nes_native_sink165.c',
                 ('bool reuse=same&&p->objects<=112/4&&','''/* The comparison includes every one of the 432 tail bytes,
      * including high attributes. Both target receipts are still required. */
     bool reuse=same&&(p->objects<=112/4 || r->writes<=16)&&'''))
        if root.name.startswith('arm'):
            # Only a true retry may wait. The first call still arrives as
            # reason 3, and actual D1/D2 progress cancels the pause.
            edit(s/'nes_native_runtime165.c',
                 ('uint32_t ack1296;', ''),
                 ('bool retry1308=reason==2 && !progress && nes_board_id==0xa7;',
                  'bool retry1308=reason==2 && !progress;'),
                 ('''    if(retry1308 && !progress && r->state==NES_NATIVE165_IDLE)
     return nes_cost474_pause(ctx,check,reason,false,84u*48u);
''',''),
                 (''' if(reason==2)
  ack1296=!progress && r->state==NES_NATIVE165_COMPLETE ? nes_cost471_now() : 0;
 if(reason==2 && !progress && r->state==NES_NATIVE165_IDLE && nes_board_id==0x95)
  return nes_cost474_pause(ctx,check,reason,false,84u*64u);''',
                  ''' if(retry1308 && !progress && (r->state==NES_NATIVE165_IDLE || r->state==NES_NATIVE165_COMPLETE))
  return nes_cost474_pause(ctx,check,reason,false,84u*48u);'''))
            if root.name in ('arm02','arm03','arm05'):
                pause={'arm02':32,'arm03':40,'arm05':64}[root.name]
                edit(s/'nes_native_runtime165.c',
                     ('return nes_cost474_pause(ctx,check,reason,false,84u*48u);',
                      f'return nes_cost474_pause(ctx,check,reason,false,84u*{pause}u);'))
            edit(s/'nes_native_sink165.c',('extern uint32_t ack1296;', ''))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
