/* SPDX-License-Identifier: MIT
 * A CRT can crop a border in the first tile. Inset only a closed left
 * box paired with another, on a stationary split. Preserve the text,
 * the divider and the right-hand box. Never touch the NES screen mask. */
static __attribute__((noinline)) unsigned border1467(
 const struct nes_native165 *s, const struct nes_native_video165 *p,
 unsigned y,const uint8_t *map,const uint8_t *source,const uint8_t *width,
 const uint8_t *dest,const uint8_t *owner){
 if(y>184 || (y&7) || p->display_mask!=30 || p->vofs[y]!=0)return 0;
 for(unsigned i=0;i<s->counts[2];i++)if(((s->objects[i]>>22)&255)<16)return 0;
 unsigned first=map[y];
 const uint16_t *top=s->maps+33*source[first];
 unsigned w=2;
 while(w<16 && top[w]==top[1])w++;
 if(w<7 || w==16 || top[0]==top[1] || top[w]==top[0] ||
    top[w+1]!=top[0] || top[w+2]!=top[1])return 0;
 unsigned bg=top[31],left=0,right=0;
 if(top[30]!=bg || top[1]==bg || top[0]==bg)return 0;
 for(unsigned n=0;n<12 && y+7<224;n++,y+=8){
  unsigned g=map[y];
  if(g!=first+n || map[y+7]!=g || width[g]!=32 || dest[g]>=32 ||
     owner[dest[g]+32]!=255 || p->vofs[y]!=0 || p->vofs[y+7]!=7)return 0;
  const uint16_t *row=s->maps+33*source[g];
  if(row[31]!=bg || row[30]!=bg)return 0;
  if(!n)continue;
  if(row[1]==bg){
   if(n==1){left=row[0];right=row[w];}
   if(left==bg || right==bg || left==right || row[0]!=left || row[w]!=right ||
      row[w+1]!=left || row[2]!=bg || row[3]!=bg)return 0;
  }else{
   if(n<3 || row[0]==left || row[0]==row[1] || row[w]==right ||
      row[w]==row[1] || row[w+1]!=left)return 0;
   for(unsigned x=2;x<w;x++)if(row[x]!=row[1])return 0;
   return n+1;
  }
 }
 return 0;
}
