# SPDX-License-Identifier: MIT
"""1289. Keep the long E9 even when the first short map is already in flight."""
from unittest.mock import patch
import sys
import stage_nes_joint1288 as prev
from stage_nes_joint1278 import once
ROOT=prev.ROOT.with_name('nes-window1289')

def make(name,mode,*,dest=None):
    trial=dest or name
    name={'budget':'split','quick':'split','twin':'pair'}.get(name,name)
    assert name in ('first','warm','raw','drain','gap','split','pair')
    with patch.object(prev,'ROOT',ROOT):
        prev.make('oam',mode,dest=trial)
    folder=ROOT/trial
    src=folder/'front/row/literal/paced/merge/B03'/mode/'link/src'
    f=src/'nes_planner211.c'
    s=once(f.read_text(),'   defer1287=g;', '''  {
   defer1287=g;
   /* map_next is zero here and g-3 already names a dirty row.
    * The previously held packet cannot include any suffix cell. */
   if(!resident->offer_map(resident->ctx,false))return fail(p,7);
  }''')
    f.write_text(s)
    f=src/'nes_plan_service200.c'
    f.write_text(once(f.read_text(),'(!p->sink->map_next || (p->buffer[4]', '(!p->sink->map_next || p->sink->hold1287 || (p->buffer[4]'))
    if name!='first':
        # Pre-index only retained slots, with the same coverage checks as 1288.
        f=src/'nes_resident211.c'
        s=once(f.read_text(),' for(unsigned i=0;i<s->ntiles;i++){',' bool holes=false;\n for(unsigned i=0;i<s->ntiles;i++){')
        s=once(s,'   if(slot==1024 || !bit(r->resident[r->target],slot))return false;', '''   if(slot==1024)return false;
   if(!bit(r->resident[r->target],slot)){slot=0;holes=true;}''')
        s=once(s,'  memcpy((uint8_t *)v->bg_keys+2*i,&tmp,2);\n }\n return true;', '''  memcpy((uint8_t *)v->bg_keys+2*i,&tmp,2);
 }
 if(holes){
  if((uint32_t)(r->map_stale[r->target]>>32)!=0xffffff || !(uint32_t)r->map_stale[r->target])return false;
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
    if name in ('drain','gap','split','pair'):
        f=src/'nes_native_sink165.c'
        # Recheck credit only after the scroll has been calculated. A bulk
        # receipt takes precedence over all remaining unissued map rows.
        count=1 if name=='drain' else 5
        s=once(f.read_text(),' if(s->left1286 || (s->plan->bank_history', ''' if(s->hold1287 && s->plan->sent && !s->plan->bulk_valid){
  bool unused;
  for(unsigned tries=0;tries<'''+str(count)+''' && !s->plan->bulk_pending;tries++)
   if(!nes_plan527_map_credit(s->plan,&unused))return false;
 }
 if(s->left1286 || (s->plan->bank_history''')
        f.write_text(s)
    if name in ('raw','drain','gap','split','pair'):
        f=src/'nes_native_sink165.c'
        f.write_text(once(f.read_text(),'if(prefix && !span(s,5,offset,raw,prefix))',
            'if(prefix && !(s->hold1287 && prefix==192 ? packet(s,2,5,offset,raw,prefix) : span(s,5,offset,raw,prefix)))'))

    if name in ('split','pair'):
        # This client has the 24-row column checker only. Preserve the
        # full-map path for every other geometry, never emit 23-row op10.
        f=src/'nes_native_sink165.c'
        s=f.read_text()
        i=s.index(' if(nes_board_id!=0x95 && mask==')
        k=s.index(' if(s->left1286 && early!=3)',i)
        s=s[:i]+s[k:]
        i=s.index('static uint32_t compare869')
        k=s.index('static unsigned right_packet869',i)
        s=s[:i]+'''static void remember869(struct right869 *h,const mapword869 *map,int same){
 (void)map;(void)same;
 h->differing=h->keep?nes_changes1278:UINT32_MAX;
 h->keep=nes_board_id==0x95;
}

'''+s[k:]
        s=once(s,'(nes_board_id==0x95?nes_changes1278:compare869(h,map))','nes_changes1278')
        f.write_text(s)
        if name=='pair':
            # The prefix and each next offer are bounded by completed groups.
            f=src/'nes_planner211.c'
            s=once(f.read_text(),'   extern bool service1288(void *);','''   extern bool service1288(void *);
   if(g>=next_offer && ((resident->map_stale[resident->target]|p->map_dirty)&(UINT64_C(1)<<(g-3)))){
    next_offer=g+3;
    if(!resident->offer_map(resident->ctx,false))return fail(p,7);
   }''')
            f.write_text(s)
if __name__=='__main__':make(*sys.argv[1:3])
