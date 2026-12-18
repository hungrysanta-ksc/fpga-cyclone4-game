# SPDX-License-Identifier: MIT
"""Issue checked right-page packets from completed groups, before tile admission."""
from unittest.mock import patch
import sys
import stage_nes_joint1293 as prev
from stage_nes_joint1278 import once
ROOT=prev.ROOT.with_name('nes-window1295')
SUB='credit/front/row/literal/paced/merge/B03'


def cut(s,a,b,text=''):
    i=s.index(a)
    return s[:i]+text+s[s.index(b,i):]


def make(name,mode,*,destination=None):
    assert name in ('n18','z18','g18','o18','pair')
    dest=destination or ROOT/name
    with patch.object(prev,'ROOT',dest):
        prev.make('credit',mode)

    src=dest/SUB/mode/'link/src'
    f=src/'nes_planner211.c'
    s=cut(f.read_text(),' unsigned defer1287=','  if(direct1275){',''' unsigned next_offer=3;
 extern bool right1295(void *,unsigned,bool *);
 bool right=false;
 for(unsigned g=0;g<groups;g++){
  if(resident->offer_map && g>=next_offer){
   if(!right1295(resident->ctx,g,&right))return fail(p,7);
   if(right || ((resident->map_stale[resident->target]|p->map_dirty)&(UINT64_C(1)<<(g-3)))){
    if(g>=9 && !right && !resident->offer_map(resident->ctx,false))return fail(p,7);
    next_offer=g+3;
   }
  }
  nes_cost474_groups++;
''')
    s=once(s,' if(defer1287==groups){\ntables1287:', ' {')
    s=once(s,'  if(defer1287!=groups)goto done1287;', '')
    s=cut(s,' if(defer1287!=groups){',' if(resident->finish_obj')
    f.write_text(once(s,'static void map_word185','static inline __attribute__((always_inline)) void map_word185'))
    f=src/'nes_native_runtime165.c'
    s=cut(f.read_text(),'bool short1287','static bool offer527')
    s=s[:s.index('bool service1293')]+'''
bool right1295(void *ctx,unsigned rows,bool *active){
 struct nes_native_runtime165 *s=ctx;
 extern bool prefix1295(struct nes_native_sink165 *,struct nes_native_video165 *,unsigned,uint32_t,bool *);
 return prefix1295(&s->sink,s->video,rows,s->resident->map_stale[s->resident->target]>>32,active);
}
'''
    s=once(s,' if(s->sink.left1286){',''' if(s->sink.hold1287 && p->sent && !p->bulk_valid){
  bool room;
  if(!nes_window532_room(p->window,&room))return false;
  if(room && !nes_plan527_map_credit(p,&room))return false;
 }
 if(s->sink.left1286){''')
    f.write_text(s)
    f=src/'nes_plan_service200.c'
    s=once(f.read_text(),'if(p->ending && p->bank_history==2 && (p->window','if(!p->sink->hold1287 && p->ending && p->bank_history==2 && (p->window')
    f.write_text(s)
    f=src/'nes_native_sink165.c'
    s=cut(f.read_text(),'/* hold==1','bool map527(','''/* Both pages below rows are immutable. Use a committed stale mask only.
 * Do not revisit an earlier prefix after issuing a left page or a bulk. */
bool prefix1295(struct nes_native_sink165 *s,struct nes_native_video165 *p,unsigned rows,uint32_t stale,bool *active){
 uint32_t dirty=stale|(uint32_t)(p->map_dirty>>32);
 uint32_t cols=maps869.differing|nes_changes1278;
 if(rows<=9 && nes_board_id==0x95 && s->plan->bank_history==2 &&
    (dirty&7)==7 && maps869.keep && cols && (cols>>__builtin_ctz(cols))>7 &&
    !s->plan->sent && !s->map_next)*active=true;
 if(*active && s->plan->count>=9 && !s->plan->sent &&
    !nes_plan549_first(s->plan))return false;
 if(!*active || s->plan->sent || rows>18 || s->plan->bulk_pending)return true;
 while(s->hold1287+3<=rows && ((dirty>>s->hold1287)&7)==7){
 unsigned at=2048+s->hold1287*64;
 if(!packet(s,24,2,at,p->map+at,192))return false;
 s->hold1287+=3;
 }
 return true;
}
''')
    s=once(s,'if(s->hold1287==2)mask&=~(UINT64_C(63)<<32);','if(s->hold1287)mask&=~(((UINT64_C(1)<<s->hold1287)-1)<<32);')
    s=cut(s,'  if(!s->map_next && early==1','  bool adjacent=')
    s=once(s,' if(s->hold1287 && s->plan->sent && !s->plan->bulk_valid){',''' if(s->hold1287 && s->plan->sent && !s->plan->bulk_valid &&
    !s->plan->bulk_pending && !s->plan->split1282)goto scroll1295;
 if(s->hold1287 && (s->plan->sent || s->plan->count>=8))return true;
 if(s->hold1287 && s->plan->sent && !s->plan->bulk_valid){''')
    s=once(s,' if(!(n&1))p->hdma[n++]=0;', 'scroll1295:\n if(!(n&1))p->hdma[n++]=0;')
    f.write_text(s)
    f=src/'nes_resident211.h'
    f.write_text(once(f.read_text(),' uint8_t first_bg_rows;', ' uint8_t first_bg_rows,next_obj1295; uint16_t next_bg1295;'))
    f=src/'nes_resident211.c'
    s=once(f.read_text(),' if(s->epoch!=epoch){',' s->next_obj1295=s->next_bg1295=0;\n if(s->epoch!=epoch){')
    s=cut(s,'  for(unsigned i=first;i<stop&&i<occupied;i++)','  if(slot==stop&&occupied<stop)', '''  /* Every newly invalid key stays used until the next BEGIN. */
  unsigned i=kind?s->next_obj1295:s->next_bg1295;
  if(i<first || q->kind==2)i=first;
  for(;i<stop&&i<occupied;i++)if((kind?s->obj[i]==UINT32_MAX:s->bg[i]==UINT16_MAX)&&
     !bit(s->used,base+i)){slot=i;break;}
  if(kind)s->next_obj1295=i;
  else if(q->kind!=2)s->next_bg1295=i;
''')
    f.write_text(s)
    if name!='n18':
        f=src/'nes_plan_service200.c'
        s=once(f.read_text(),'if(mode==NES_MAP553 && p->bank_history==2 && p->window && p->window->last[1]==2 &&','''if(mode==NES_MAP553 && p->bank_history==2 && p->window && p->window->last[1]==2 &&
     !(p->sink->hold1287 && p->sink->bg_next>=12) &&''')
        s=once(s,'  if(!flags && i>=3)p->pressure|=1;', '''  if(!flags && !i && mode==NES_MAP553 && p->poll_limit>1 &&
     p->sink->hold1287 && p->sink->bg_next>=12 && p->window->last[0]==7)continue;
  if(!flags && i>=3)p->pressure|=1;''')
        f.write_text(s)
    if name in ('o18','g18','pair'):
        f=src/'nes_native165.c'
        def step(x):
            for _ in range(8):
                x=((x<<1)^(7 if x&128 else 0))&255
            return x
        values=[step(i) for i in range(16)]+[step(i<<4) for i in range(16)]
        assert all(step(x)==values[x&15]^values[16+(x>>4)] for x in range(256))
        s=cut(f.read_text(),' uint8_t crc=0;',' return crc;', ''' static const uint8_t tab[32]={'''+','.join(map(str,values))+'''};
 uint8_t crc=0;
 while(length--){
  unsigned x=crc^*data++;
  crc=tab[x&15]^tab[16+(x>>4)];
 }
''')
        f.write_text(s)
    if name in ('pair','o18'):
        f=src/'nes_plan_service200.c'
        condition='p->sink->bg_next>=8'
        if name=='pair':
            condition='p->sink->bg_next>=8 && !(p->sink->bg_next&3)'
        f.write_text(f.read_text().replace('p->sink->bg_next>=12',condition))
if __name__=='__main__':
    make(*sys.argv[1:])
