# SPDX-License-Identifier: MIT
"""1288. Poll the existing producer while committing the deferred map suffix."""
import sys
from unittest.mock import patch
import stage_nes_joint1287 as base
from stage_nes_joint1278 import once
ROOT=base.ROOT.with_name('nes-window1288')

def make(trial,mode,*,dest=None):
    dest=dest or trial
    assert trial in ('row','twice','fifo','left','compact','lead','project','ahead','span','rescue','oam','bound','tail','beam')
    with patch.object(base.parent,'ROOT',ROOT/dest):
        base.parent.make('front',mode)
    src=ROOT/dest/'front/row/literal/paced/merge/B03'/mode/'link/src'
    base.transform(src,'prefix')
    f=src/'nes_planner211.c'
    s=f.read_text()
    a=s.index('  /* The original prefix')
    b=s.index('   unsigned base=',a)
    test='g==defer1287+3' if trial=='row' else 'g==defer1287+3 || g==defer1287+13'
    if trial=='tail':test='g==defer1287+3 || g+1==groups'
    s=s[:a]+'''  /* Only the tile producer may use this opportunity. The last
   * three-row run may still straddle the suffix under construction. */
  for(unsigned g=defer1287;g<groups;g++){
   extern bool service1288(void *);
   if(('''+test+''') && !service1288(resident->ctx))return fail(p,7);
'''+s[b:]
    f.write_text(s)
    f=src/'nes_native_runtime165.c'
    f.write_text(f.read_text()+'''
bool service1288(void *ctx){
 struct nes_native_runtime165 *s=ctx;
 bool idle;
 return !s->plan.sent || nes_plan527_map_credit(&s->plan,&idle);
}
''')

    if trial in ('fifo','left'):
        # Allow an ordered SEAL behind OAM reuse, with the full credit
        # check in send() and the final identity check in drain().
        f=src/'nes_sink_window184.c'
        f.write_text(once(f.read_text(),'(uint16_t)(s->sent-s->retired)<=2 &&','(uint16_t)(s->sent-s->retired)<=4 &&'))
    if trial=='left':
        f=src/'nes_planner211.c'
        s=f.read_text()
        s=once(s,'   extern bool service1288(void *);','''   extern bool service1288(void *);
   if(g==defer1287+8 && !resident->offer_map(resident->ctx,false))return fail(p,7);''')
        f.write_text(s)

    if trial in ('compact','lead'):
        # Queue a single immutable raw row instead of splitting it into
        # short runs. Leave the inactive target checks and OAM proof intact.
        f=src/'nes_native_sink165.c'
        s=once(f.read_text(),'if(prefix && !span(s,5,offset,raw,prefix))', '''if(prefix && !(s->hold1287 && prefix==192 ? packet(s,2,5,offset,raw,prefix) : span(s,5,offset,raw,prefix)))''')
        s=once(s,'if(reuse && s->strip_dma_seen)','if(reuse && (s->strip_dma_seen || s->hold1287))')
        f.write_text(s)
    if trial in ('lead','ahead','span','rescue'):
        # At g=defer the first short run is wholly inside the completed prefix.
        # Do not allow the map helper to advance during the suffix stores.
        f=src/'nes_planner211.c'
        s=once(f.read_text(),'   defer1287=g;', '''  {
   defer1287=g;
   if(!resident->offer_map(resident->ctx,false))return fail(p,7);
  }''')
        f.write_text(s)

    if trial in ('project','ahead','span','rescue'):
        # Ordinary tags are unique. If every BG key has a retained slot,
        # reserve only resident hits, and leave target misses to slot().
        # OBJ and exceptional groups never read the partial BG index.
        f=src/'nes_resident211.c'
        s=once(f.read_text(),' for(unsigned i=0;i<s->ntiles;i++){',' bool holes=false;\n for(unsigned i=0;i<s->ntiles;i++){')
        s=once(s,'   if(slot==1024 || !bit(r->resident[r->target],slot))return false;', '''   if(slot==1024)return false;
   if(!bit(r->resident[r->target],slot)){slot=0;holes=true;}''')
        s=once(s,'  memcpy((uint8_t *)v->bg_keys+2*i,&tmp,2);\n }\n return true;', '''  memcpy((uint8_t *)v->bg_keys+2*i,&tmp,2);
 }
 if(holes){
  for(unsigned i=0;i<s->ntiles;i++){
   uint16_t slot;memcpy(&slot,(uint8_t *)v->bg_keys+2*i,2);
   if(slot){
    set(r->used,slot);r->hits++;
    if(v->bg_count<=slot)v->bg_count=slot+1;
   }
  }
  memcpy(v->hdma,v->bg_keys,2*s->ntiles);
 }
 return !holes;''')
        f.write_text(s)

    if trial in ('span','rescue'):
        f=src/'nes_planner211.c'
        s=f.read_text()
        a=s.index('   extern bool service1288')
        b=s.index('   unsigned base=',a)
        s=s[:a]+'''   if(g>=next_offer && ((resident->map_stale[resident->target]|p->map_dirty)&(UINT64_C(1)<<(g-3)))){
    next_offer=g+3;
    if(!resident->offer_map(resident->ctx,false))return fail(p,7);
   }
'''+s[b:]
        f.write_text(s)
        f=src/'nes_native_sink165.c'
        s=f.read_text()
        s=once(s,' if(s->left1286 || (s->plan->bank_history', ''' if(s->hold1287 && s->plan->sent && !s->plan->bulk_valid){
  bool empty;
  if(!nes_plan527_map_credit(s->plan,&empty))return false;
  if(!s->plan->bulk_pending)return true;
 }
 if(s->left1286 || (s->plan->bank_history''')
        f.write_text(s)
        f=src/'nes_native_runtime165.c'
        f.write_text(f.read_text().split('bool service1288(void *ctx)')[0])
        if trial=='rescue':
            f=src/'nes_resident211.c'
            s=once(f.read_text(),' if(holes){',' if(holes){\n  if((uint32_t)(r->map_stale[r->target]>>32)!=0xffffff || !(uint32_t)r->map_stale[r->target])return false;')
            f.write_text(s)

    if trial in ('oam','tail','beam'):
        f=src/'nes_native_sink165.c'
        f.write_text(once(f.read_text(),'if(reuse && s->strip_dma_seen)',
            'if(reuse && (s->strip_dma_seen || s->hold1287))'))
    if trial=='bound':
        f=src/'nes_sink_window184.c'
        # Preserve the short queue barrier for a sparse strip. send()
        # obtains the next real credit before it can issue SEAL.
        f.write_text(once(f.read_text(),'(uint16_t)(s->sent-s->retired)<=2 &&',
            '((uint16_t)(s->sent-s->retired)<=2 || s->last[3] || s->last[2]>=16) &&'))

if __name__=='__main__':make(*sys.argv[1:3])
