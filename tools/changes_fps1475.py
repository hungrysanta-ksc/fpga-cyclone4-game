# SPDX-License-Identifier: MIT
"""Paired with the V47 collector. Keep all cache hits subject to the original checks."""
from prepare_boards1311 import edit


def apply(src):
    edit(src/'nes_planner211.c',
        ('const bool wave=nes_board_id==0xa2 || (unsigned)(nes_board_id-0xb1)<=2;', '''bool wave=nes_board_id==0xa2 || (unsigned)(nes_board_id-0xb1)<=2;
 /* VRC7 shares V47. Preserve anchored dialogue when no translated line exists. */
 if(nes_board_id==0xb4)for(unsigned i=0;i<224;i++)
  if((s->raster[i]>>15)&31){wave=true;break;}'''),
        ('if(!wave && prior_fine<8 && !(special_maps', 'if(prior_fine<8 && !(special_maps'),
        ('unsigned span=0,base=p->hofs[first[g]]>>3;', '''unsigned span=0,base=p->hofs[first[g]]>>3,edge1475=1;'''),
        ('if(dx>span)span=dx;', '''if(dx>span)span=dx;
   if(dx==1 && ((s->raster[y]>>25)&1))edge1475=(s->raster[y]>>20)&31;'''),
        ('''memcpy(&word,p->map+at,2);
   map_word185(p,at^2048,word);''','''/* Column 33 can differ from column 1 on a nametable boundary.
    * Only use an already validated word of this same destination row. */
   unsigned src1475=(base+(x==1?edge1475:x))&63;
   memcpy(&word,p->map+2*((src1475/32)*1024+row1309*32+src1475%32),2);
   map_word185(p,at^2048,word);'''),
        ('memset(head,255,64);','''memset(head,255,64);
 /* After BG finish, use the next 32 scratch bytes to protect upcoming
  * physical sprite tags during eviction. Aliases affect priority only. */
 uint8_t *future1475=next+128;
 memset(future1475,0,32);'''),
        ('next[i]=head[owner];head[owner]=(uint8_t)i;', '''next[i]=head[owner];head[owner]=(uint8_t)i;
  unsigned id1475=nes_obj_tag1023(v);
  if(id1475>=s->ntiles)return fail(p,9);
  unsigned tag1475=s->physical[id1475]&255;
  future1475[tag1475>>3]|=1u<<(tag1475&7);'''))
    edit(src/'nes_resident211.c',
        ('''  if(slot==stop)for(unsigned i=first;i<stop;i++){
   unsigned j=kind ? ((nes_board_id==0xa7?2:4)*s->serial+i)&127 : i;
   if(!bit(s->used,base+j)){slot=j;break;}
  }''','''  if(slot==stop)for(unsigned i=first;i<stop;i++){
   unsigned j=kind ? ((nes_board_id==0xa7?2:4)*s->serial+i)&127 : i;
   if(bit(s->used,base+j))continue;
   if(slot==stop)slot=j;
   if(!kind || !bit((const uint8_t *)v->bg_keys+864,s->obj[j]&255)){slot=j;break;}
  }'''))
    edit(src/'nes_native_sink165.c',
        (''' if(!objects || different1393(b+112,b+116,396))
  return span(s,4,0,b,544,false);
 return packet(s,2,4,0,b,112)&&packet_wire(s,8,4,112,b+112,4,400)&&packet(s,2,4,512,b+512,32);''',
         ''' unsigned n=objects>28?objects*4:112;
 if(n>384 || different1393(b+n,b+n+4,508-n))
  return span(s,4,0,b,544,false);
 return span(s,4,0,b,n,false)&&packet_wire(s,8,4,n,b+n,4,512-n)&&packet(s,2,4,512,b+512,32);'''),
        ('oam227(s,p->oam,p->objects || p->groups*8>=224)','oam227(s,p->oam,p->objects)'))
    edit(src/'nes_planner211.c',
        ('if(groups>28 && !compact1158', '''unsigned spare1475=32;
 if(groups>28 && !compact1158'''),
        ('''  if(groups<32 && raw_count>2 && raw_count-__builtin_popcount(flat1473)<=2){
   for(unsigned x=0;x<32;x++)map_word185(p,2*(31*32+x),0);''','''  if(raw_count>2 && raw_count-__builtin_popcount(flat1473)<=2){
   /* Free a physical row for a fully verified backdrop. Repoint only
    * identity rows having the same 33 cells and CGRAM bank. The source
    * must have no translation, the destination may extend beyond 32. */
   if(groups==32){
    for(unsigned i=1;i<32 && spare1475==32;i++){
     unsigned y=first[i];
     if(special_maps & (1u<<(s->rows[y]>>3)))continue;
     if(wave)while(y<end[i] && !((s->raster[y]>>15)&31))y++;
     if(wave && y!=end[i])continue;
     const uint16_t *m=s->maps+(s->rows[first[i]]>>3)*33;
     for(unsigned j=0;j<i;j++){
      if(special_maps & (1u<<(s->rows[first[j]]>>3)))continue;
      const uint16_t *q=s->maps+(s->rows[first[j]]>>3)*33;
      if(bank[i]!=bank[j] || *m!=*q || different1393(m,q,66))continue;
      for(y=first[i];y<end[i];y++){
       p->hofs[y]=(p->hofs[first[j]]&~7u)|(p->hofs[y]&7);
       p->vofs[y]=(p->vofs[y]+8*(j-i))&1023;
      }
      spare1475=i;
      break;
     }
    }
    if(spare1475==32)goto keep1475;
   }
   unsigned blank1475=spare1475<32?spare1475:31;
   for(unsigned x=0;x<32;x++)map_word185(p,2*(blank1475*32+x),0);'''),
        ('slots[i]=255;p->vofs[y]=247-(y&~7u);','slots[i]=255;p->vofs[y]=(blank1475*8-1-(y&~7u))&1023;'),
        ('p->groups=(uint8_t)groups;p->bg_count=1;', 'keep1475: p->groups=(uint8_t)groups;p->bg_count=1;'),
        ('  nes_cost474_groups++;','''  if(g==spare1475)goto done1475;
  nes_cost474_groups++;'''),
        ('if(resident->finish_bg_row&&(--resident->first_bg_rows', 'done1475: if(resident->finish_bg_row&&(--resident->first_bg_rows'))
