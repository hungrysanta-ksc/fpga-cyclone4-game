# SPDX-License-Identifier: MIT
"""ARM-only candidate. Reuse all 27 checked 1373 bitstreams."""
from prepare_fps1373 import OUT as OLD,REPO,NAME,edit
import sys,shutil
BASE=OLD/'arm12'
OUT=OLD.parent/'nes-window1374'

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
                    d=d.replace(key+b'1373',key+b'1374')
                assert d!=f.read_bytes()
                f.write_bytes(d)
            edit(s/'nes_native_runtime165.c',
                 ('bool ok=s->transfer(s->ctx,tx,rx,n);','''uint32_t at1374=*(volatile uint32_t *)0xe0001004;
 bool ok=s->transfer(s->ctx,tx,rx,n);
 /* An IDLE status has no pending POP. Remember the observation
  * interval, never infer a hardware-ready edge from a lone D1. */
 if(ok && nes_board_id!=0x84 && opcode==0xd0 && s->receiver->state==NES_NATIVE165_IDLE){
  if(rx[2]&1){ptrcache[1864]=*(volatile uint32_t *)0xe0001004;ptrcache[1865]=1;}
  else ptrcache[1863]=at1374;
 }else if(ok && opcode==0xd2 && nes_board_id!=0x84 && ptrcache[1865]<0x1000000){
  /* D2 metadata, in order: offer to read, release to capture,
   * capture to offer. Read only the three accepted block stamps. */
  ptrcache[1865]=(ptrcache[1865]<<8)|(rx[5]>>1);
 }'''),
                 ('4*(1760+12*8+7)','4*1902'),('4*(12*8+7)','4*(1902-1760)'),
                 ('  finish_header950();','''  uint32_t obs[3];
  if(nes_board_id!=0x84){
   memcpy(obs,ptrcache+1863,sizeof obs);
   ptrcache[1863]=0;
  }
  '''),
                 ('peak[7]=now-ptrcache[1859];','''peak[7]=now-ptrcache[1859];
    uint32_t *window=ptrcache+1866+3*nes_budget210.bin;
    window[0]=obs[0]?first1310-obs[0]:0;
    window[1]=first1310-obs[1];
    window[2]=obs[2];'''))
        f=s/'nes_native165_bulk.inc'
        d=f.read_text()
        a=d.index('/* nes_return_delay')
        b=d.index('static bool idle1279',a)
        d=d[:a]+'''/* Preserve all four >=2 us CS guards. Use the live RUN counter
 * only on verified fast endpoints. Fall back to the normal timer
 * if unavailable, stopped or outside RUN. No retry of any SPI byte. */
static __attribute__((noinline)) bool settle1299(const struct nes_rom_spi_io *io,bool host){
 if(host && io->wait_us==wait_us && nes_cost471_available){
  uint32_t start=nes_cost471_now();
  for(unsigned i=0;i<64;i++){
   if(!nes_cf86_check094())return false;
   if((uint32_t)(nes_cost471_now()-start)>=168u)return true;
  }
 }
 io->wait_us(io->ctx,2);
 return nes_cf86_check094();
}

'''+d[b:]
        f.write_bytes(d.encode())
        edit(s/'nes_native_runtime165.c',
            ('if(!planner221(s))return fail(s,NES_RUNTIME165_DISPLAY);','''/* No resident ROM head to prime. Let append batch the ZERO
   * and contiguous BG records until the existing capacity/END fence. */
  s->plan.early=s->plan.bank_history==1;
  if(!planner221(s))return fail(s,NES_RUNTIME165_DISPLAY);'''),
            ('bool retry1308=reason==2 && !progress && (nes_board_id==0xa7 || NES_MX195(nes_board_id));',
             'bool retry1308=reason==2 && !progress && nes_board_id==0xa7;'),
            ('if(!nes_native165_poll(r,transfer,s))return fail(s,NES_RUNTIME165_RECEIVE);\r\n }\r\n nes_trace166.receive_ticks',
             '''/* One additional empty check before returning to the pad loop.
   * transfer() services STOP and the deadline on both sides of D0. */
  for(unsigned i=0;i<2;i++){
   if(!nes_native165_poll(r,transfer,s))return fail(s,NES_RUNTIME165_RECEIVE);
   if(r->state!=NES_NATIVE165_IDLE)break;
  }
 }
 nes_trace166.receive_ticks'''))
        edit(s/'nes_plan_service200.c',
             ('if(!p->sink->hold1287 && p->ending && p->bank_history==2 &&',
              '''/* A checked descriptor and at least two free queue credits
    * need no extra drain. Keep the bank receipt and all DMA checks. */
   if(!p->sink->hold1287 && p->ending && p->bank_history==2 &&
      (uint16_t)(p->window->sent-p->window->retired)>2 &&'''),
             ('if(encoded[0]==0x81){','''if(encoded[0]==0x80 && p->bank_history && p->bytes==7*p->count){
  /* Only reorder contiguous seven-byte BG records in this unsent
   * packet. Exclude ZERO/OBJ/END and extended records explicitly. */
  unsigned j=0;
  while(j<at && p->buffer[4+j]==0x80)j+=7;
  if(j==at)while(at){
   uint8_t *prev=p->buffer+4+at-7;
   if((unsigned)(prev[3]|prev[4]<<8)<=q->slot)break;
   memcpy(prev+7,prev,7);at-=7;
  }
  p->obj_start=(uint8_t)(p->bytes+n);
 }else if(encoded[0]==0x81){'''))
        # The binary log uses cost471 and budget210. These old counters
        # have no reader in the linked RUN or the on-disk record.
        f=s/'nes_native_runtime165.c'
        d=f.read_text()
        for field in ('receive_ticks','build_ticks','seal_ticks'):
            d=d.replace('nes_trace166.'+field+'+=s->ticks(s->ctx)-nes_trace166.mark_tick;','')
        d=d.replace('nes_trace166.mark_tick','mark1374').replace('uint32_t cost_mark471;', 'uint32_t cost_mark471,mark1374;')
        d=d.replace('nes_trace166.last_display_tick=', 'uint32_t last1374=').replace('nes_trace166.last_display_tick','last1374')
        f.write_bytes(d.encode())
        f=s/'nes_native165.c'
        d=f.read_text()
        if mode=='debug':
            # The old block1029 callback is empty on the debug link.
            assert 'void block1029(unsigned begin,unsigned gen,unsigned n,const uint32_t *t){}' in (s/'nes_budget210.c').read_text()
            assert 'void input900(uint16_t g){}' in (s/'nes_budget210.c').read_text()
            assert 'void finish_header950(void){}' in (s/'nes_budget210.c').read_text()
            for line in ('if(s->state==NES_NATIVE165_COMPLETE)input900(s->generation);','uint32_t t[5];t[0]=nes_cost471_now();','t[1]=nes_cost471_now();',
                         'unsigned begin=n>=12 && rx[1]==0xe0 && rx[2]==0;',
                         't[2]=nes_cost471_now();','t[4]=nes_cost471_now();',
                         'begin|=(unsigned)(rx[5]&0xfe);','t[3]=nes_cost471_now();',
                         'block1029(begin | ((unsigned)tok<<16) | ((s->state==NES_NATIVE165_COMMITTED)<<8),s->generation,n,t);'):
                assert d.count(line)==1
                d=d.replace(line,'')
        d=d.replace('nes_trace166.obj_line=(uint8_t)y;nes_trace166.obj_load=depth[y];','')
        edit(s/'nes_menu_diagnostic.c', ('memset(&nes_trace166,0,sizeof(nes_trace166));',''))
        f.write_bytes(('\n'.join(x for x in d.split('\n') if 'nes_trace166_record(' not in x)).encode())
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
