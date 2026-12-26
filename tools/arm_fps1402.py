# SPDX-License-Identifier: MIT
"""Order compact BG requests and serve short terminal E9 bursts on the shared ARM path."""
from prepare_fps1402 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
def prepare(root):
    if root.name not in ('order','orderserve','orderservefast','orderservefastrotate2'):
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
                    d=d.replace(key+b'1398',key+b'1402')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        rt=s/'nes_native_runtime165.c'
        plan=s/'nes_plan_service200.c'
        sink=s/'nes_native_sink165.c'
        # Slot assignment has ended for each record. Keep ZERO at the
        # front, END at the end and never cross an extended/OBJ record.
        if 'order' in root.name:
            edit(plan,('if(encoded[0]==0x80 && p->bank_history && p->bytes==7*p->count){',
                'if(encoded[0]==0x80 && p->bank_history){'),
                ('unsigned j=0;\n  while(j<at && p->buffer[4+j]==0x80)j+=7;\n  if(j==at)while(at){',
                 'unsigned first=at && p->buffer[4]==0x82 ? 3 : 0;\n  unsigned j=first;\n  while(j<at && p->buffer[4+j]==0x80)j+=7;\n  if(j==at)while(at>first){'))
            if 'rotate' in root.name:
                edit(plan,('p->bank_history==2 && p->count>=8 && b[4]==0x82',
                     '(p->bank_history==2 || (p->bank_history==1 && n==3+7*(p->count-1))) && p->count>=8 && b[4]==0x82'))
                if mode=='debug':edit(s/'snes.c',('crc=%lx ok=%d ram=%d diff=%ld same=%ld unsaved=%ld','crc %lx %d %d %ld %ld %ld'))
                (s/'snes.c').touch()
        if 'serve' in root.name:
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
        if 'fast' in root.name:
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
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
