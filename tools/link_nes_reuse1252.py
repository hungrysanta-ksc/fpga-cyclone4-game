# SPDX-License-Identifier: MIT
"""Keep verified immutable ROM metadata across display STOP, never across begin."""
from pathlib import Path
import sys
from link_nes_overlap1251 import receiver as base,once,run,window,UNITS

def receiver(source,target):
    base(source,target)
    f=target.with_name("nes_native_runtime165.c")
    t=f.read_text()
    # Zero forces full verification even for a valid zero header CRC.
    t=once(t,"bool first=!cold1246.serial;", """/* Begin requires an immutable ROM. Display STOP clears residency,
  * not the checksums from this session's successful full verification. */
 bool first=!header1247;""")
    t=once(t,"if(first)header1247=c;\n else if(c!=header1247)return false;","uint32_t header=c;\n if(!first&&c!=header1247)return false;")
    t=once(t,"return !first||~c==s->content_epoch;", """if(first){
  if(~c!=s->content_epoch)return false;
  header1247=header;
 }
 return true;""")
    t=once(t,"memset(s->video,0,sizeof *s->video);","""/* Preserve CHR CRCs at 2304..3327. The planner initializes patch
  * and scratch before use. Clear all staged tile data and display state. */
 memset((uint8_t *)s->video+3328,0,sizeof *s->video-3328);""")
    t=once(t,"origin1248=0;","origin1248=0;header1247=0;")
    t=once(t,"memcpy(table+len,v->patch.mode,162);memcpy(table+len+162,v->patch.enable,81);\n  memcpy(table+len+243,v->patch.size,6);len+=249;","""_Static_assert(offsetof(struct nes_native_video165,patch.enable)==2210 &&
                 offsetof(struct nes_native_video165,patch.size)==2292,"patch pad");
  /* mode and enable are adjacent. The size words follow one alignment byte. */
  memcpy(table+len,(uint8_t *)&v->patch+2048,243);
  memcpy(table+len+243,v->patch.size,6);len+=249;""")
    t=once(t," uint32_t chr, end;\n","")
    t=once(t,'memcmp(buf,"NES\\032",4)','*(const crc1247 *)(void *)buf!=0x1a53454eu')
    t=once(t,"unsigned chr=16u+16384u*buf[4],end=chr+8192u*buf[5];","unsigned chr=16u+16384u*buf[4],npages=16u*buf[5];")
    t=once(t,"f_size(&a->file)!=end","f_size(&a->file)!=chr+512u*npages")
    t=once(t,"page<(end-chr)/512","page<npages")
    t=once(t,"tag>=(end-chr)/16","tag>=npages*32")
    # 4864..5439 is free between the sector and the dense tile arena.
    # Slot zero is the list terminator. Keep file reads in ascending order.
    start=t.index(" /* Group by physical page.")
    end=t.index(" if(first){\n  if(~c",start)
    t=t[:start]+""" uint8_t *heads=buf+512,*next=heads+256,*offset=next+160;
 memset(heads,0,256);
 for(unsigned i=1;i<(unsigned)r->bg_slots+r->obj_slots;i++){
  unsigned j=i<r->bg_slots?i:128+i-r->bg_slots;
  unsigned id=j<128?j:j+896;
  uint16_t tag=j<128?r->bg[j]:r->obj[j-128];
  if(tag>=npages*32)return false;
  if((r->resident[0][id>>3]|r->resident[1][id>>3])&(1u<<(id&7)))continue;
  offset[j]=tag&31;
  next[j]=heads[tag>>5];heads[tag>>5]=j;
 }
 for(unsigned page=0;page<npages;page++){
  unsigned j=heads[page];
  if(!first&&!j)continue;
  if(!guard(s)||(!first&&f_lseek(&a->file,chr+page*512)!=FR_OK)||
     !read1246(&a->file,buf,512))return false;
  uint32_t check=crc_block1247(0,buf,512,tab);
  if(first){
   c=crc_block1247(c,buf,512,tab);
   pages[page]=check;
  }else if(check!=pages[page])return false;
  for(;j;j=next[j])memcpy(tiles+j*16,buf+16*offset[j],16);
 }
"""+t[end:]
    f.write_text(t)

if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=receiver,window_stage=window,
        optimize=("-flto","-flto-partition=one","-Wl,-u,nes_diag_begin,-u,nes_diag_observe,-u,nes_diag_progress,-u,nes_cf86_check094,-u,nes_checkpoint112,-u,nes_menu_classify076","-Oz"),rebuild=UNITS+("nes_sink_spi165","nes_css108","nes_cf86_session094","nes_diag_platform","nes_diag_runtime","nes_cost471","nes_menu_return","nes_checkpoint112","nes_menu076","hwinfo","crc32"),
        receiver_flags=("-Oz","-flto"),runtime_flags=("-Oz","-flto"))
