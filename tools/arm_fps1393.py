# SPDX-License-Identifier: MIT
"""Bounded input and receipt polling for the shared ARM path."""
from prepare_fps1393 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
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
                    d=d.replace(key+b'1392',key+b'1393')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        runtime=s/'nes_native_runtime165.c'
        idle={'pace':56,'arm01':56,'arm02':56,'arm09':40}.get(root.name,56)
        edit(runtime,('<84u*16u',f'<84u*{idle}u'))
        if root.name!='pace':
            # An actual receipt is still required. Re-polling a consumed
            # head 12 times does not make that receipt more authoritative.
            sink=s/'nes_native_sink165.c'
            plan=s/'nes_plan_service200.c'
            if root.name not in ('arm09','arm10','arm11'):
                edit(plan,('''    for(unsigned i=0;i<12;i++)\r\n     if(!nes_window184_drain(p->window,ack))return fail(p,5);''',
               '''    if(!nes_window184_drain(p->window,ack))return fail(p,5);'''))
                edit(sink,('s->plan->window->last[1]==4?1:12','1'),('!wait_map880(s->plan->window,8)','!wait_map880(s->plan->window,1)'))
        if root.name=='arm02':
            # Check existing E9 credit while an earlier, independently
            # acknowledged tile owns its bank. The descriptor path below
            # still waits for consumption before exchanging bulk_until.
            edit(plan,('if(p->bank_history==2 && !complete485(p))return false;',
                       'if(phase!=NES_PLAN215_FLUSH && p->bank_history==2 && !complete485(p))return false;'),
                      ('if(phase==NES_PLAN215_FINISH&&!complete485(p))','if(!complete485(p))'))
        if root.name in ('arm03','arm04'):
            # Only a free producer credit. Deferred descriptors keep their
            # original split/identity checks and bulk receipts.
            edit(plan,('(p->ending || (bg675(p)', '(!p->split1282 || p->ending || (bg675(p)'))
        if root.name in ('arm04','cmp05','arm06','arm07','arm08','arm09','arm10','arm11'):
            edit(s/'nes_plan_wire199.h',('bool identity=true;for(unsigned i=0;i<16;i++){if(q->row[i]>7)return 0;if(q->row[i]!=i/2)identity=false;}',
            'bool identity=!__builtin_memcmp(q->row,nes_identity_plan.row,16);if(!identity)for(unsigned i=0;i<16;i++)if(q->row[i]>7)return 0;'))
        if root.name in ('cmp05','arm06','arm07','arm08','arm09','arm10','arm11'):
            # All callers use equality on normal ARM memory. No half-word
            # alignment assumptions and no reading past a short tail.
            edit(s/'snes.c',('snes_reset_loop: cmd=%hhx','reset %hhx'),('combo reset: resetButtonState: %hhx','combo %hhx'),('SaveRAM CRC: 0x%04lx; saving %s','SRAM %04lx %s'),('periodic save (changed/retry)' if mode=='debug' else 'periodic save (sram contents keep changing or previous save failed)','save retry'),('cwd addr=%lx  fdaddr=%lx','cwd %lx %lx'),('Finished rom hash: %08lx','hash %08lx'))
            for name in ('nes_resident211.c','nes_native_sink165.c','nes_planner211.c','nes_plan_wire199.h'):
                path=s/name
                d=path.read_bytes().replace(b'__builtin_memcmp(',b'memcmp(').replace(b'memcmp(',b'different1393(')
                path.write_bytes(b'extern int different1393(const void *,const void *,unsigned);\n'+d)
            with (s/'nes_resident211.c').open('a') as out:
                out.write("""
__attribute__((noinline)) int different1393(const void *a,const void *b,unsigned n){
 const unsigned char *x=a,*y=b;
 while(n>=4){
  uint32_t vx,vy;
  memcpy(&vx,x,4);memcpy(&vy,y,4);
  if(vx!=vy)return 1;
  x+=4;y+=4;n-=4;
 }
 return memcmp(x,y,n);
}
""")
        if root.name in ('arm06','arm07','arm08','arm09','arm10','arm11'):
            edit(plan,('  if(!wait485(p))return false;', '  if(!(flags&4) && !wait485(p))return false;'))
            edit(runtime,('reason==0 ? 84u*64u','reason==0 ? 84u*48u' if root.name=='arm09' else 'reason==0 ? 84u*24u'))
        if root.name in ('arm07','arm08','arm09','arm10','arm11'):
            # A descriptor already progressed the producer. No empty
            # retry interval. The next poll checks STOP and the receipt.
            edit(plan,('}else if(!wait485(p))return false;', '}else if(!(flags&4) && !wait485(p))return false;'))
            # Ordinary row: high bits include all epoch, patch and reserved
            # bits. Validate the coarse map index and the layer mask.
            edit(s/'nes_planner211.c',('  if(patched(s,y)){\n   if(s->raster[y]>>53', '  uint32_t hi1393=(uint32_t)(s->raster[y]>>32);\n  if((hi1393>>12)<palettes && (((hi1393>>4)^p->display_mask)&0xef)==0 &&\n     (s->rows[y]>>3)<s->counts[0]/33)continue;\n  if(patched(s,y)){\n   if(s->raster[y]>>53'))
        if root.name=='arm08':
            # Borrow SPI on alternate queue credits when the last D0 was
            # empty. Never defer a started block or the first SEAL probe.
            edit(runtime,('if(reason==4 || (s->prefetch_left', 'if(reason==4 && r->state==NES_NATIVE165_IDLE && (s->transport.sent&1))return check(ctx);\n if(reason==4 || (s->prefetch_left'))
        if root.name in ('arm10','arm11'):
            # Offer the next 3 rows only behind an already dirty, complete
            # six-row prefix. Never borrow a future row from stale history.
            edit(s/'nes_planner211.c',('if((g>=9 || (g==3','if((g>=9 || (g==6 && (p->map_dirty&63)==63) || (g==3'))
        if root.name=='arm11':
            # Use the first full prefix even when the changed run begins
            # after a clean top margin. All three rows already exist.
            edit(s/'nes_planner211.c',('(p->map_dirty&63)==63','(p->map_dirty&56)==56'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
