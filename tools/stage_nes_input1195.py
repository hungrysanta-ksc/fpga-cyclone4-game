# SPDX-License-Identifier: MIT
"""Intern checked provisional map extents before the late metadata block."""
import argparse
from pathlib import Path

from link_nes_borrow1192 import run
from nes_delta231 import once
from stage_nes_input1194 import stage as stage_1194


def stage(source, destination):
    stage_1194(source, destination)
    native = destination.read_text()
    helpers = """
/* No exception or OBJ is admitted during the provisional map phase.
 * Existing entries therefore already have BG usage. Keep low slot numbers
 * in first-occurrence order, including overlapping intra-extent copies. */
static bool intern_map1195(struct nes_native165 *s,uint16_t *cell){
 unsigned value=*cell,tag=value&16383;
 unsigned h=(tag*UINT32_C(0x9e3779b1))>>22;
 for(;;h=(h+1)&1023){
  unsigned entry=s->directory[h];
  if(!entry){
   unsigned id=s->ntiles;
   if(id==512)return false;
   s->ntiles=id+1;s->directory[h]=id+1;s->physical[id]=tag;
   s->usage[id>>2]|=1u<<((id&3)*2);
   *cell=(value&0xc000)|id;return true;
  }
  if(s->physical[entry-1]==tag){
   *cell=(value&0xc000)|(entry-1);return true;
  }
 }
}

/* counts[2] is unassigned until the declaration. During 2237 ingress
 * it bounds the map prefix whose cells already hold provisional slots. */
static bool intern_literals1195(struct nes_native165 *s,unsigned end){
 for(unsigned i=s->counts[2];i<end;i++){
  if(!intern_map1195(s,&s->maps[i]))return false;
 }
 return true;
}

/* The original receiver allocates exception slots first. Recover the
 * original raw map and empty directory when the declaration requests any
 * exceptions. Ordinary, wide, and CHR-RAM inputs use their original path. */
static void restore_tags1195(struct nes_native165 *s){
 for(unsigned i=0;i<s->counts[2];i++){
  unsigned v=s->maps[i];
  s->maps[i]=(v&0xc000)|s->physical[v&511];
 }
 memset(s->directory,0,sizeof(s->directory));
 memset(s->physical,0,s->ntiles*sizeof(s->physical[0]));
 memset(s->usage,0,(s->ntiles+3)/4);
 s->ntiles=0;
}
"""
    native = once(native, "/* Keep the original words", helpers + "\n/* Keep the original words")
    native = once(native, "  for(unsigned i=0;i<s->counts[0];i++){",
                  "  if(s->last_tile!=65534)for(unsigned i=0;i<s->counts[0];i++){")
    native = once(native, "  bool declaration=index==5;", "  bool declaration=index==5,early_maps=false;")
    native = once(native, "    s->records-=pad;s->at[0]=count;\n   }",
                  """    s->records-=pad;s->at[0]=count;
   }
   if(s->counts[2]){
    if(e)restore_tags1195(s);
    else{
     if(!intern_literals1195(s,count))return fail(s,34);
     early_maps=true;
    }
   }""")
    native = once(native, "s->last_tile=65535;s->state", "s->last_tile=early_maps?65534:65535;s->state")
    native = once(native, " s->at[0]+=count;s->records+=count;return true;",
                  """ /* The entire raw extent, including all counted lengths, distances and
  * inner CRC, has passed. Its copies now refer to already converted cells.
  * Only literal tags require a hash lookup. No new frame storage is used. */
 if(!s->counts[1]){
  if(!intern_literals1195(s,start))return fail(s,34);
  unsigned pos=6,cell=0;
  while(pos<n){
   unsigned cmd=b[pos++];
   if(cmd&128){
    unsigned back=distance[(cmd>>5)&3],len=(cmd&31)+1;
    while(len--){dst[cell]=dst[cell-back];cell++;}
   }else{
    unsigned len=cmd+1;
    pos+=2*len;
    while(len--)if(!intern_map1195(s,&dst[cell++]))return fail(s,34);
   }
  }
  s->counts[2]=start+count;
 }
 s->at[0]+=count;s->records+=count;return true;""")
    destination.write_text(native)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.output, receiver_stage=stage)
