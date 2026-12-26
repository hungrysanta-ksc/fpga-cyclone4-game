# SPDX-License-Identifier: MIT
"""Order compact BG requests and serve short terminal E9 bursts on the shared ARM path."""
from prepare_fps1403 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
def prepare(root):
    if root.name not in ('plain','sort','early','both','paced','verifygap','fast'):
        raise ValueError(root.name)
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1398',key+b'1403')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        rt=s/'nes_native_runtime165.c'
        plan=s/'nes_plan_service200.c'
        sink=s/'nes_native_sink165.c'
        # Slot assignment has ended for each record. Keep ZERO at the
        # front and END at the end. The compact control stops at a
        # full-length record. The selected variant below also sorts
        # full BG records, always stopping at OBJ.
        if root.name in ('sort','both','paced','verifygap','fast'):
            edit(plan,('if(encoded[0]==0x80 && p->bank_history && p->bytes==7*p->count){',
                'if(encoded[0]==0x80 && p->bank_history){'),
                ('unsigned j=0;\n  while(j<at && p->buffer[4+j]==0x80)j+=7;\n  if(j==at)while(at){',
                 'unsigned first=at && p->buffer[4]==0x82 ? 3 : 0;\n  unsigned j=first;\n  while(j<at && p->buffer[4+j]==0x80)j+=7;\n  if(j==at)while(at>first){'))
        if root.name in ('early','both','paced','verifygap','fast'):
            # If the terminal E9 includes actual tiles in addition to ZERO
            # and END, query it before putting the palette into the queue.
            edit(plan,('p->sent++;p->bytes=0;p->count=0;',
                       'unsigned offered=p->count;p->sent++;p->bytes=0;p->count=0;'),
                ('if(p->bank_history && p->sent==1 && !p->ending)',
                 'if(p->bank_history && p->sent==1 && (!p->ending || offered>2))'))
        # Check all 1152 bits of the final coverage proof. memcpy keeps
        # unaligned byte arrays well defined for this toolchain.
        edit(sink,('for(unsigned i=0;i<144;i++)if(r->used[i]&~(r->resident[r->target][i]|r->dirty[i]))return fail(s,5);',
          """_Static_assert(sizeof r->used==144 && sizeof r->dirty==144 && sizeof r->resident[0]==144,"coverage");
 for(unsigned i=0;i<144;i+=4){
  uint32_t used,retained,written;
  memcpy(&used,r->used+i,4);memcpy(&written,r->dirty+i,4);
  memcpy(&retained,r->resident[r->target]+i,4);
  if(used&~(retained|written))return fail(s,5);
 }"""))
        if root.name in ('early','both','paced','verifygap','fast'):
            # Small batches can start before palette. A longer mixed
            # BG/OBJ stream needs the first queue consumer to keep up.
            edit(plan,('unsigned offered=p->count;', 'unsigned offered=p->count;bool prime=offered<=11 || p->bytes==6+(offered-2)*7;'),
                    ('(!p->ending || offered>2)', '(!p->ending || (prime && offered>2))'))
        # Compact only UART diagnostics. No SD log schema or bitstream change.
        edit(s/'fpga.c',('fpga_pgm: configuring FPGA, attempts left: %d','FPGA tries left %d'),
                 ('fpga_pgm: %d bytes programmed','FPGA %d B'),
                 ('fpga_pgm: FPGA failed to configure after %d tries.','FPGA config failed x%d'),
                 ('fpga_rompgm: %d bytes programmed','ROM FPGA %d B'),
                 ('fpga_pgm: no response from FPGA trying to initiate configuration!', 'FPGA config no response!'))
        (s/'fpga.c').touch()
        edit(s/'fpga.c',('fpga_pgm: PROGB is stuck high!','FPGA PROGB high!'),
                 ('fpga_pgm: DONE is stuck high!','FPGA DONE high!'),
                 ('fpga_pgm: no DONE from FPGA! Retrying','FPGA no DONE; retry'))
        (s/'fpga.c').touch()
        if root.name in ('paced','verifygap','fast'):
            # ARM diagnostic labels only, retain format arguments.
            edit(s/'memory.c',('rom header map: %02x; mapper id: %d','map %02x id %d'),
                 ('DSPx game. Loading firmware image %s...','DSPx %s'),
                 ('ramsize=%x ramslot=%hx rammask=%lx','RAM %x %hx %lx'),
                 ('gsu=%x sa1=%x srambase=%lx sramsize=%lx','GSU%x SA1%x RAM %lx %lx'),
                 ('r213fen=%d is_u16=%d filename=%s','r213f%d u16%d %s'))
            (s/'memory.c').touch()
            # SPI returns D2 before the encoder can offer the next map block.
            # Spend only the unused part of the interval after verified lookup.
            # A stopped DWT cannot spin forever. D0 token and CRC remain mandatory.
            native=s/'nes_native165.c'
            edit(native,('if(!s->next_kind && !s->wide && !prepare1287(s,s->at[0]))return fail(s,34);',
                 '''if(!s->next_kind && !s->wide){
  uint32_t mark=nes_cost471_now();
  if(!prepare1287(s,s->at[0]))return fail(s,34);
  if(nes_cost471_available){
   for(unsigned i=0;i<256 && (uint32_t)(nes_cost471_now()-mark)<84u*29u;i++){}
  }
 }'''))
            if root.name=='verifygap':
                edit(native, ('<84u*29u','<84u*32u'))
            # Do not consume time borrowed from a live SEAL or output credit.
            edit(native, ('nes_native165_transfer_fn fn,void *ctx){\n if(!s||!fn||s->state==NES_NATIVE165_FAILED',
                          'nes_native165_transfer_fn fn,void *ctx,bool foreground){\n if(!s||!fn||s->state==NES_NATIVE165_FAILED'),
                         ('if(nes_cost471_available){','if(foreground && s->at[0]<s->counts[0] && nes_cost471_available){'))
            edit(s/'nes_native165.h', ('nes_native165_poll(struct nes_native165 *,nes_native165_transfer_fn,void *);',
                                     'nes_native165_poll(struct nes_native165 *,nes_native165_transfer_fn,void *,bool);'))
            data=rt.read_bytes()
            poll=b'nes_native165_poll(r,transfer,s)'
            assert data.count(poll)==3
            rt.write_bytes(data.replace(poll,poll[:-1]+b',false)',1).replace(poll,poll[:-1]+b',true)'))
            edit(s/'memory.c', ('RAM %x %hx %lx\\nromsize=%x rommask=%lx','RAM %x %hx %lx\\nROM %x %lx'),
                 ('ramsize=%x rammask=%lx\\nromsize=%x rommask=%lx','RAM %x %lx\\nROM %x %lx'))
        if root.name=='fast':
            # Accept full BG records as well as the 7-byte form. Decode
            # lengths from the generated prefix, never fetch past an OBJ.
            before=plan.read_bytes().decode()
            start=before.index('if(encoded[0]==0x80 && p->bank_history){')
            end=before.index('}else if(encoded[0]==0x81)',start)
            edit(plan,(before[start:end],"""if(!q->kind && p->bank_history){
  uint8_t *b=p->buffer+4;
  unsigned j=at && *b==0x82 ? 3 : 0;
  unsigned pos=at;
  while(j<at){
   const uint8_t *r=b+j;
   unsigned step=7;
   if(*r==0){
    step=16;
    for(unsigned m=r[1];m;m&=m-1)step+=2;
    r++;
   }else if(*r!=0x80)break;
   if(pos==at && (unsigned)(r[3]|r[4]<<8)>q->slot)pos=j;
   j+=step;
  }
  if(j==at && pos<at){
   memmove(b+pos+n,b+pos,at-pos);
   at=pos;
  }
  p->obj_start=(uint8_t)(p->bytes+n);
 """))
            # No scan or shift for an already ordered compact run.
            edit(plan, ("  unsigned pos=at;", """  unsigned pos=at;
  if(at>j && at==7u*p->count-(j?4u:0u) &&
     (unsigned)(b[at-4]|b[at-3]<<8)<=q->slot)j=at;"""))
            edit(s/'memory.c', ('attempting to load BSX BIOS /sd2snes/bsxbios.bin...', 'BSX load /sd2snes/bsxbios.bin'),
                 ('attempting to load BS data file /sd2snes/bsxpage.bin...', 'BSX load /sd2snes/bsxpage.bin'),
                 ('load_sram_offload: skipping 512b header', 'SRAM skip 512B header'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
