/* SPDX-License-Identifier: MIT
 * A blank IRQ seam need not change scroll. A normal row has a certificate
 * from all 256 settled PPU samples. The one patched line is checked in ARM.
 * Place the surrounding band on its natural row using transparent tile 0.
 * Use the second map page only after proving both shared edge columns.
 * Return 0 for ordinary planning, -1 on staging failure, 1 on success. */
static __attribute__((noinline)) int panes1466(const struct nes_native165 *s,
 struct nes_native_video165 *p,struct nes_resident211 *r,unsigned line,unsigned *empty){
 unsigned count=s->counts[0]/33,phase=s->rows[0]&7;
 unsigned raw=line;
 if(!s->patch_count){
  for(line=1;line<224;line++)
   if(((s->raster[line]^s->raster[line-1])>>33)&7)break;
  if(line==224)return 0;
 }
 unsigned start=line-((line+phase)&7);
 if(start>216 || !start || s->counts[5]!=32 || patched(s,0))return 0;
 for(unsigned y=start;y<start+8;y++)
  if(y!=raw && (!(s->raster[y]&(UINT64_C(1)<<43)) || ((s->rows[y]^((y+phase)&7))&7)))return 0;
 for(unsigned i=0;i<s->counts[3];i++)
  if(((s->exceptions[i]>>6)&8191)/33-start>=8)return 0;
 /* The group index on the wire is modulo 32. Walk it in raster order,
  * ignoring only raw rows, and require every advertised group exactly once
  * as a contiguous interval. No wrap guessed across a missing group. */
 uint8_t *map=p->hdma,*width=map+224,*owner=width+64,*dest=owner+64,*source=dest+64,*len=source+64;
 memset(width,0,64);memset(owner,255,64);memset(dest,255,64);memset(len,0,64);
 unsigned last=~0u,items=0,prior=~0u;
 for(unsigned y=0;y<224;y++){
  if(y!=raw){
   unsigned g=s->rows[y]>>3;
   if(last==~0u || (last&31)!=g)last++;
   if((last&31)!=g || last>=count)return 0;
  }
  unsigned id=y-start<8?count:last;
  unsigned fy=id==count?(y+phase)&7:s->rows[y]&7;
  unsigned d=(y+((fy-y)&7))/8;
  /* The same physical row can be repeated on adjacent screen rows.
   * Let the longest fragment keep the natural scroll position. */
  if(!items || source[items-1]!=id || prior!=d){
   if(items==64)return 0;
   source[items++]=id;prior=d;
  }
  unsigned g=items-1;
  map[y]=g;
  unsigned fine_x=(s->raster[id==count?0:y]>>30)&7;
  p->hofs[y]=fine_x;
  if(!width[g] || fine_x)width[g]=32+!!fine_x;
  len[g]++;
  if(owner[d]==255 || len[g]>len[owner[d]]){
   if(owner[d]!=255)dest[owner[d]]=255;
   owner[d]=g;dest[g]=d;
  }
  p->vofs[y]=fy;
 }
 if(last+1!=count)return 0;
 /* A bank change can split off the first fine row of a border. Only
  * fold a certified empty singleton into the following fragment. Both
  * bitplanes are suppressed by the COOL generator, never by tag aliasing. */
 unsigned clipped=255;
 if(nes_board_id==0xbf && start+9<224 && (s->raster[start+8]&(UINT64_C(1)<<43))){
  unsigned y=start+8,a=map[y],b=map[y+1];
  if(!p->vofs[y] && p->vofs[y+1]==1 && len[a]==1 && dest[a]==255 && dest[b]!=255){
   width[a]=0;map[y]=b;clipped=b;
   p->hofs[y]=p->hofs[y+1];
  }
 }
 for(unsigned i=0;i<count;i++)
  for(unsigned x=0;x<33;x++)if(!tile(s,s->maps[i*33+x]&16383,1))return 0;
 for(unsigned g=0;g<items;g++)if(width[g] && dest[g]==255){
  /* Prefer a compatible peer on the same physical Y. Keep unpaired
   * rows free for fragments with different edge columns. */
  unsigned d=64;
  unsigned first=0;
  while(first<224 && map[first]!=g)first++;
  if(first==224)return 0;
  unsigned natural=(first+((p->vofs[first]-first)&7))/8;
  for(unsigned i=0;i<32;i++){
   unsigned j=32+((natural+i)&31);
   if(owner[j]!=255 || owner[j-32]==255)continue;
   unsigned a=owner[j-32];
   if(source[a]==count || source[g]==count)continue;
   if((a==clipped || g==clipped) && (width[a]==33 || width[g]==33))continue;
   if(width[a]==33 && s->maps[source[a]*33+32]!=s->maps[source[g]*33])continue;
   if(width[g]==33 && s->maps[source[g]*33+32]!=s->maps[source[a]*33])continue;
   d=j;break;
  }
  if(d==64){
   for(d=0;d<32;d++)if(owner[d]==255)break;
   if(d==32)return 0;
  }
  dest[g]=d;owner[d]=g;
 }
 for(unsigned y=0;y<224;y++){
  unsigned d=dest[map[y]];
  p->hofs[y]|=(d&32)*8;
  p->vofs[y]=(p->vofs[y]+8*(d&31)-y-1)&1023;
 }
 if(!r)return 1;
 *empty=start | (clipped!=255?256:0);
 p->patch_count=0;p->groups=items;p->bg_count=1;
 extern bool confirm1287(void *);
 if(r->offer_map && r->serial>2 && !confirm1287(r->ctx))return -1;
 struct nes_plan191 z={0};z.generation=s->generation;z.kind=2;
 if(nes_resident211_slot(r,p,0,&z,false)!=0)return -1;
 extern void nes_turn1436(const struct nes_native_video165 *,bool,bool);
 if(LEFT1435)nes_turn1436(p,false,true);
 for(unsigned g=0;g<items;g++)if(width[g]){
  unsigned d=dest[g];
  for(unsigned x=0;x<width[g];x++){
   unsigned word=0;
   if(source[g]<count){
    unsigned cell=s->maps[source[g]*33+x],tag=cell&16383;
    struct nes_plan191 q=nes_identity_plan;q.generation=s->generation;q.tag=s->physical[tag];
    uint64_t key=tag|UINT64_C(0x3fdad91b48900000);
    if(g==clipped){q.mask=254;key|=UINT64_C(1)<<62;}
    unsigned slot=nes_resident211_slot(r,p,key,&q,false);
    if(slot>=1024)return -1;
    word=0x2000|((cell>>14)<<10)|slot;
   }
   unsigned c=((d&32)+x)&63;
   map_word185(p,2*((d&31)*32+(c&31)+((c&32)*32)),word);
  }
  if(r->finish_bg_row&&(--r->first_bg_rows==0||g+1==items)&&!r->finish_bg_row(r->ctx))return -1;
 }
 memset(p->hdma,0,544);
 return 1;
}

/* Before D3, the previous transfer has finished. Its scroll scratch can
 * be reused without touching either displayed bank or resident keys. */
bool admit1466(const struct nes_native165 *s,struct nes_native_video165 *p){
 if(nes_board_id!=0xbf || s->counts[0]>1386 || s->patch_count>1 ||
    (s->raster[0]>>36&24)!=24)return false;
 unsigned line=224;
 if(s->patch_count){
  for(line=0;line<224 && !patched(s,line);line++){}
  if(line==224)return false;
  for(unsigned x=0;x<256;x++)if(s->raw_pixels[x]!=s->palette[0])return false;
 }
 for(unsigned y=0;y<224;y++)if(y!=line && (patched(s,y)||backdrop1046(s,y)))return false;
 return panes1466(s,p,NULL,line,NULL)>0;
}
