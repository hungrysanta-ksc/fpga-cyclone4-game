# SPDX-License-Identifier: MIT
"""Keep physical BG rows stable across holes in the line assignment."""
from prepare_boards1311 import edit


def apply(src,trial):
    assert trial in ('release1476','common','steady','uniform','bands')
    edit(src/'nes_planner211.c',
             ('Downgrade on any missing band.', 'Overflow groups fill empty bands first.'),
             ('if(groups>28 && !compact1158','if(groups>=28 && !compact1158'),
             ('!origin && s->patch_count>=2){','!origin && (wave || s->patch_count>=2)){'),
             ('unsigned tail=28;\n  unsigned bands=0;', '''/* A long repeated row can cover more than one 8-line band.
   * Keep the dominant row in each populated band, then fill holes
   * using overflow rows. HDMA and both map pages use the same order. */
  unsigned tail=32;'''),
             ('if(prev==255){order[band]=i;bands++;}', 'if(prev==255)order[band]=i;'),
             ('    if(tail==groups)break;\n',''),
             ('  if(tail==groups && bands==28){','''  for(unsigned i=0;i<groups;i++)
   if(i>=28 || order[i]==255)order[i]=order[--tail];
  {'''))
    if trial=='bands':return
    # Only all-backdrop lines can leave the raw path. Remaining
    # composed rows keep their slot order and original OBJ exclusions.
    edit(src/'nes_planner211.c',
         ('else if(flat1378 && !compact1158 && groups<32){',
          'else if(flat1378 && !compact1158 && groups<32 && !(wave && groups>=28 && !origin)){'),
         ('if(raw_count>2 && raw_count-__builtin_popcount(flat1473)<=2){',
          'if(flat1473 && raw_count-__builtin_popcount(flat1473)<=2){'))
    edit(src/'nes_planner211.c',
         ('''     if(wave && y!=end[i])continue;
     const uint16_t *m=s->maps+(s->rows[first[i]]>>3)*33;''',
          '''     const uint16_t *m=s->maps+(s->rows[first[i]]>>3)*33;
     /* A fully uniform span also covers every translated edge.
      * Source and destination use the same 33 words and palette. */
     if(wave && y!=end[i] && different1393(m,m+1,64))continue;'''),
         (''' if(wave){
  unsigned span=0,base=p->hofs[first[g]]>>3,edge1475=1;''',
          ''' if(wave){
  const uint16_t *cells=s->maps+(s->rows[first[g]]>>3)*33;
  if(!s->counts[3] && !different1393(cells,cells+1,64))goto done1475;
  unsigned span=0,base=p->hofs[first[g]]>>3,edge1475=1;'''))
    if trial=='uniform':return
    edit(src/'nes_planner211.c',
         ('if(flat1473 && raw_count-', 'if(flat1473 && !(two1476 && raw_count==2) && raw_count-'),
         ('uint16_t base=inherit?p->generation:0;', '''uint16_t base=inherit?p->generation:0;
 /* A size hint from a displayed predecessor only. The current frame
  * still supplies all pixels, row masks, scroll and DMA metadata. */
 bool two1476=inherit && p->patch_count==2;'''),
         ('   unsigned blank1475=spare1475<32?spare1475:31;', '''   /* Keep two packed rows if possible. A change between one
    * and two can force the receiver to reinitialize 2048 bytes. */
   if(two1476 && raw_count>2)
    while(raw_count-__builtin_popcount(flat1473)<2)flat1473&=flat1473-1;
   unsigned blank1475=spare1475<32?spare1475:31;'''))

    if trial in ('release1476','common'):
        edit(src/'nes_planner211.c',
             ('Borrow864 of its8192 bytes','Borrow 864 of its 8192 bytes'),
             (''' /* After BG finish, use the next 32 scratch bytes to protect upcoming
  * physical sprite tags during eviction. Aliases affect priority only. */
 uint8_t *future1475=next+128;
 memset(future1475,0,32);''',''' /* Keep the exact OBJ keys at 3072..3583 intact. The raw serializer
  * uses this upper half only after all sprite lookups finish.
  * Aliases and partial masks affect eviction preference only. */
 _Static_assert(offsetof(struct nes_native_video165,obj_keys)+sizeof p->obj_keys<=4096 &&
                sizeof p->bg_keys>=8192,"OBJ hint scratch");
 uint8_t *future1475=(uint8_t *)p->bg_keys+4096;
 memset(future1475,0,4096);'''),
             ('unsigned tag1475=s->physical[id1475]&255;', 'unsigned tag1475=((s->physical[id1475]&127)<<8)|((unsigned)(v>>38)&255);'))
        edit(src/'nes_resident211.c',
             ('(const uint8_t *)v->bg_keys+864,s->obj[j]&255',
              '(const uint8_t *)v->bg_keys+4096,((s->obj[j]&127)<<8)|((s->obj[j]>>16)&255)'))

    if trial=='release1476':
        edit(src/'nes_planner211.c',
             ('bool two1476=inherit && p->patch_count==2;', '''bool two1476=inherit && p->patch_count==2;
 /* A cold two-line source already fits. Collapse it only when
  * continuing a compact one-line sequence from a displayed frame. */
 bool one1476=inherit && p->patch_count==1;'''),
             ('!(two1476 && raw_count==2)','!(raw_count==2 && !one1476)'))
