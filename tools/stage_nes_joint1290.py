# SPDX-License-Identifier: MIT
"""1290. A short left run can lend its publication slot to committed right rows."""
import sys
from unittest.mock import patch
import stage_nes_joint1289 as prev
from stage_nes_joint1278 import once

ROOT=prev.ROOT.with_name('nes-window1290')
ROWS={'prefix':3,'two':6,'three':9,'after':3,'parallel':6,'overlap':6,'check':6,'wide':9,'shared':9,'credit':9,'bridge':9,'runs':6,'refresh':9}

def make(name,mode,*,dest1292=None):
    count=ROWS[name]
    with patch.object(prev,'ROOT',ROOT):
        prev.make('split',mode,dest=dest1292 or name)
    # The staging scripts write to the trial directory before linking.
    src=ROOT/(dest1292 or name)/'front/row/literal/paced/merge/B03'/mode/'link/src'
    f=src/'nes_planner211.c'
    s=f.read_text()
    i=s.index('   /* map_next is zero')
    k=s.index('  }',i)
    s=s[:i]+'''   /* At entry g only rows [0,g) of BOTH pages are final. */
   extern bool prefix1290(void *,unsigned);
   if(!prefix1290(resident->ctx,g))return fail(p,7);
'''+s[k:]
    f.write_text(s)
    f=src/'nes_native_runtime165.c'
    f.write_text(f.read_text()+'''
bool prefix1290(void *ctx,unsigned groups){
 struct nes_native_runtime165 *s=ctx;
 extern bool right1290(struct nes_native_sink165 *,struct nes_native_video165 *,unsigned);
 return right1290(&s->sink,s->video,groups);
}
''')
    f=src/'nes_native_sink165.c'
    s=f.read_text()
    if name in ('runs','refresh'):
        s=once(s,'s->hold1287 && prefix==192 ? packet(s,2,5,offset,raw,prefix) : span(s,5,offset,raw,prefix)','span(s,5,offset,raw,prefix)')
    s=once(s,'bool map527(','''/* hold==1 is just a deferral. Only after every checked enqueue
 * succeeds may the prefix be excluded from this generation's next scan.
 * BEGIN clears hold, including after STOP and cold restart. */
bool right1290(struct nes_native_sink165 *s,struct nes_native_video165 *p,unsigned groups){
 if(groups<ROWS1290 || nes_board_id!=0x95 || !maps869.keep ||
    !maps869.differing || s->hold1287!=1)return true;
 for(unsigned row=0;row<ROWS1290;row+=3){
  unsigned at=2048+row*64;
  if(!packet(s,24,2,at,p->map+at,192))return false;
 }
 s->hold1287=2;
 return true;
}
bool map527('''.replace('ROWS1290',str(count)))
    s=once(s,' if(s->left1286 && early!=3)',f''' if(s->hold1287==2)mask&=~(UINT64_C({(1<<count)-1})<<32);
 if(s->left1286 && early!=3)''')
    if name in ('after','parallel','overlap','check','wide','shared','credit','bridge','runs','refresh'):
        # If the last change still fits one strip, keep op10 available.
        first=3 if name in ('overlap','shared','bridge') else 0
        s=once(s,' if(groups<', ''' unsigned start=0;
 if(s->hold1287==3){
  start=FIRST1290;
 }else{
  if(!maps869.differing || (maps869.differing>>__builtin_ctz(maps869.differing))<=7)return true;
  if(groups<'''.replace('FIRST1290',str(first)))
        s=once(s,' for(unsigned row=0;row<', ''' }
 for(unsigned row=start;row<''')
        s=once(s,'  unsigned at=2048+row*64;',f'''  if(s->hold1287!=3 && row=={first}){{s->hold1287=3;return true;}}
  unsigned at=2048+row*64;''')
        if name in ('credit','bridge','refresh'):
            # The E8 poll otherwise sees three unretired packets in the
            # local shadow. E0 alone can release room for this new E8.
            s=once(s,' s->hold1287=2;', ''' bool room;
 if(!nes_window532_room(s->plan->window,&room))return false;
 s->hold1287=2;''')
        f.write_text(s)
        # Only the deferred suffix can enter with hold=3. No other map
        # callbacks occur between the two halves of the offer.
        f=src/'nes_planner211.c'
        s=once(f.read_text(),'  for(unsigned g=defer1287;g<groups;g++){','''  extern bool resume1290(void *);
  if(!resume1290(resident->ctx))return fail(p,7);
  for(unsigned g=defer1287;g<groups;g++){''')
        if name in ('check','wide','shared','refresh'):
            s=once(s,'g==defer1287+3 || g==defer1287+13','g==defer1287 || g==defer1287+10')
        f.write_text(s)
        f=src/'nes_native_runtime165.c'
        s=f.read_text()+'''
bool resume1290(void *ctx){
 struct nes_native_runtime165 *s=ctx;
 return s->sink.hold1287!=3 || prefix1290(ctx,0);
}
'''
    f.write_text(s)

if __name__=='__main__':make(*sys.argv[1:3])
