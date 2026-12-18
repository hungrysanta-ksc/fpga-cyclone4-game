# SPDX-License-Identifier: MIT
"""Choose between compact columns and an already confirmed right-page burst."""
from unittest.mock import patch
import sys
import stage_nes_slots1296 as prev
from stage_nes_slots1296 import SUB, once
from stage_nes_slots1295 import cut

ROOT=prev.ROOT.with_name('nes-window1297')


def make(name,mode):
    with patch.object(prev,'ROOT',ROOT):
        prev.make(name,mode)
    src=ROOT/name/SUB/mode/'link/src'
    # The first dirty triplet and committed stale rows at both ends
    # hint at a split update or high OBJ pressure. Every emitted row
    # still passes the existing dirty, coverage and immutable-row tests.
    f=src/'nes_native_sink165.c'
    s=once(f.read_text(),'cols && (cols>>__builtin_ctz(cols))>7 &&','cols && ((cols>>__builtin_ctz(cols))>7 || ((stale&7) && (stale>>8) && ((stale!=0xffffffu && (cols>>__builtin_ctz(cols))==7) || overlap1287(s->plan->ctx)))) &&')
    s=once(s,'!s->plan->bulk_pending && !s->plan->split1282)goto scroll1295;', '''!s->plan->bulk_pending && !s->plan->split1282){
  bool ready;
  if(!nes_plan527_map_credit(s->plan,&ready))return fail(s,5);
  goto scroll1295;
 }''')
    f.write_text(s)
    f=src/'nes_planner211.c'
    s=once(f.read_text(),'p->map_dirty|=UINT64_C(1)<<(at/64);','''/* 64 rows in little-endian ARM memory. */
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error map_dirty byte order
#endif
  ((unsigned char *)&p->map_dirty)[at>>9]|=1u<<((at>>6)&7);''')
    s=cut(s,'   for(unsigned x=0;x<256;x++){','   slots[raw_count-1]', '''   uint32_t fill=0x01010101u*s->palette[0];
   for(unsigned x=0;x<256;x+=4){
    uint32_t pixels4;memcpy(&pixels4,pixels+x,4);
    different|=pixels4^fill;
   }
   if(different&0xc0c0c0c0u)return fail(p,15);
''')
    s=cut(s,'    /* Cortex-M4 is little endian. Gather','    /* All input pixels', '''    /* Transpose eight validated 6-bit palette indexes. Reverse byte
     * order so the leftmost NES pixel becomes bit 7 in each plane. */
    unsigned lo=__builtin_bswap32(right),hi=__builtin_bswap32(left);
    unsigned a=(lo^(lo>>7))&0x00aa00aau,b=(hi^(hi>>7))&0x00aa00aau;
    lo^=a^(a<<7);hi^=b^(b<<7);
    a=(lo^(lo>>14))&0x0000ccccu;b=(hi^(hi>>14))&0x0000ccccu;
    lo^=a^(a<<14);hi^=b^(b<<14);
    a=(lo^(hi<<4))&0xf0f0f0f0u;
    lo^=a;hi^=a>>4;
    memcpy(dst,&lo,2);lo>>=16;
    memcpy(dst+16,&lo,2);memcpy(dst+32,&hi,2);
''')
    # Keep the validated row positions. Compact toward the front when
    # a backdrop replaces raw data and terminate at the first hidden row.
    s=once(s,'uint8_t slots[7];unsigned raw_count','uint8_t slots[7],lines[8];unsigned raw_count')
    s=once(s,'   slots[raw_count-1]=different!=0;', '''   lines[raw_count-1]=(uint8_t)y;
   slots[raw_count-1]=different!=0;''')
    s=once(s,'  slots[i]=(!backdrop_used||slots[i])?p->patch_count++:255;', '''  if(!backdrop_used||slots[i]){
   lines[p->patch_count]=lines[i];slots[i]=p->patch_count++;
  }else slots[i]=255;
 lines[p->patch_count]=224;''')
    s=cut(s,'  unsigned offset=0;\n  for(unsigned y=0;y<224;){','   if(offset+6>81)', '''  unsigned offset=0,index=0;
  for(unsigned y=0;y<224;){
   bool raw=lines[index]==y;
   unsigned n=y;
   if(raw){
    do {index++;n++;} while(n<224 && lines[index]==n);
   }else n=lines[index]-y>127 ? y+127 : lines[index];
''')
    s=once(s,'  p->vofs[y]=(uint16_t)(((groups-1)*8+fy-y-1)&1023);','''  p->vofs[y]=(uint16_t)(((groups-1)*8+fy-y-1)&1023);
  /* A consecutive fine Y advances in step with y. No remapping, palette
   * transition, wrap or raw row may enter the run. Preserve fine X. */
  if(!compact1158 && !s->counts[3]){
   while(prior_fine<7 && y<223 && s->rows[y+1]==s->rows[y]+1 &&
         !patched(s,y+1) && !backdrop1046(s,y+1) && epoch(s,y+1)==e){
    p->hofs[y+1]=(p->hofs[y]&~7u)|((s->raster[y+1]>>30)&7);
    p->vofs[y+1]=p->vofs[y];prior_fine++;y++;
   }
   end[groups-1]=(uint8_t)(y+1);
  }''')
    f.write_text(once(s,'static inline __attribute__((always_inline)) void map_word185','static __attribute__((noinline)) void map_word185'))
    # Keep the same per-byte recurrence and read exactly the given length.
    f=src/'crc.S'
    s=f.read_text()
    step=s[s.index('        ldrb.w',s.index('blockloop:')):s.index('        subs',s.index('blockloop:'))]
    s=once(s,'blockloop:', '''        cmp r2,#4
        blo 2f
1:
'''+step*4+'''        subs r2,r2,#4
        cmp r2,#4
        bhs 1b
2:      cbz r2,3f
blockloop:''')
    f.write_text(once(s,'        bx      lr                    // return\n\n        /* uint16_t crc_xmodem_block','3:      bx      lr                    // return\n\n        /* uint16_t crc_xmodem_block'))
    # Only the bucket changes. find221 still compares each full key
    # and selects the lowest matching slot even on collisions.
    f=src/'nes_resident211.c'
    s=f.read_text().replace('){invalidate_page(s,','){if(changed)invalidate_page(s,')
    assert s.count('if(changed)invalidate_page(')==2
    s=once(s,'h^=h>>16;\n h*=UINT32_C(0x45d9f3b);h^=h>>16;','h^=h>>16;h^=h>>8;')
    f.write_text(s)
    # A checked BG claim may precede scroll and fill. The two heads
    # leave the original receipt inside the four-credit window. When
    # the next producer is still busy, retry up to six checked E8 reads.
    f=src/'nes_plan_service200.c'
    s=once(f.read_text(),'p->window->last[0]==7)continue;',
           '(p->window->last[0]==7 || p->window->last[1]==5))continue;')
    s=once(s,'!flags && !i && mode==NES_MAP553 && p->poll_limit>1',
           '!flags && i<5 && mode==NES_MAP553 && i+1<p->poll_limit')
    s=once(s,'      (uint16_t)(p->window->sent-p->window->retired)<=2)return true;', '''      (uint16_t)(p->window->sent-p->window->retired)<=2){
    /* An owned BG plus at most one preceding head leaves credit for
     * the adjacent pair. The next poll still checks bulk_until. */
    if(mode==NES_MAP553 && p->sink->hold1287 && p->sink->bg_next>=12 &&
       !p->bulk[1])p->sink->map_pair683=true;
    return true;
   }''')
    f.write_text(s)

if __name__=='__main__':
    make(*sys.argv[1:])
