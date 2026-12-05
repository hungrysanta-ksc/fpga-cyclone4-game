"""Shared legacy/wide receiver and full-link cost experiment, no SD image."""
from pathlib import Path
import re,shutil
import arm_exrom1094 as wide
from arm_exrom1094 import ARM,ROOT,OUT as PREV,between
from prepare_exrom1094 import SRC

OUT=PREV.with_name("nes-cart1095")
FILES="nes_native165.h nes_native165.c nes_plan191.h nes_plan_wire199.h nes_planner211.c nes_resident211.c".split()


def part(s,a,b):
    return s[s.index(a):s.index(b,s.index(a))]


def generate():
    OUT.mkdir(exist_ok=True)
    for f in FILES+["crc.S","nes_native_video165.h","nes_resident211.h","nes_trace166.h"]:
        shutil.copyfile(PREV/f,OUT/f)
    h=(OUT/"nes_native165.h").read_text().replace("uint8_t exception_hi[16];","bool wide;")
    (OUT/"nes_native165.h").write_text(h.replace("Required tag/kind bitmap","Transient physical tag directory").replace("ntiles,missing,","ntiles,"))
    # No sentinel fills or second comparisons: only alt_valid selects lanes.
    service=(ARM/"nes_plan_service200.c").read_text().replace(" for(unsigned i=0;i<8;i++)end.alt[i]=UINT16_MAX;","")
    (OUT/"nes_plan_service200.c").write_text(service)
    resident=(OUT/"nes_resident211.c").read_text()
    resident=between(resident,"sizeof q->row) &&",";\n}","sizeof q->row)")
    (OUT/"nes_resident211.c").write_text('#pragma GCC optimize ("Oz")\n'+resident)
    planner=(OUT/"nes_planner211.c").read_text()
    planner=between(planner,"unsigned low_tag=(e>>19)","unsigned pos=","unsigned low_tag=e>>19;")
    planner=planner.replace("memset(q.alt,255,sizeof q.alt);","").replace(" .alt={65535,65535,65535,65535,65535,65535,65535,65535}","")
    # IDs now index all 512 entries directly. Slot zero is reserved for blank.
    planner=between(planner,"  unsigned tag=cell&16383;uint16_t cached;","  /*484",r"""  unsigned tag=cell&16383;
  if(!tile(s,tag,1))return fail(p,6);
  uint16_t cached;uint8_t *entry=p->hdma+2*tag;memcpy(&cached,entry,2);
  if(!((exceptional>>x)&1) && cached){
   slot=cached;
  }else{
""")
    planner=planner.replace("cached=(signature<<10)|slot;","cached=slot;")
    (OUT/"nes_planner211.c").write_text(planner)
    w=(PREV/"nes_native165.c").read_text()
    s=(ARM/"nes_native165.c").read_text()
    s=between(s,"/* Kirby uses","static bool logical_record",part(w,"static int intern","static bool logical_record")+r"""
/* Keep the original words until the last legacy block CRC has passed.
 * The directory is dead before raw_pixels aliases it. Select the lowest
 * complete physical OBJ page, regardless of input order. */
static bool finish_tiles1023(struct nes_native165 *s){
 if(!s->wide){
  for(unsigned i=0;i<s->counts[0];i++){
   unsigned v=s->maps[i];
   int id=intern(s,v&16383,1);if(id<0)return false;
   s->maps[i]=(v&0xc000)|id;
  }
  for(unsigned i=0;i<s->counts[2];i++){
   uint64_t v=s->objects[i];
   unsigned t=nes_obj_tag1023(v);
   if(!(t&7) && (uint8_t)(v>>38)==255 &&
      (!s->obj_page_plus_one964 || t+1<s->obj_page_plus_one964))page964(s,t);
  }
 }
 for(unsigned i=0;i<s->counts[2];i++){
  uint64_t v=s->objects[i];
  int id=intern(s,(v&8191)|((v>>49)<<13),2);if(id<0)return false;
  s->objects[i]=(v&UINT64_C(0x1ffffffffe000))|id;
 }
 return true;
}

""")
    s=s.replace("  if(NES_PATTERN_RAM){", """  bool wide=nes_board_id==0x8c && nes_cart_bytes>0x140000;
  if(wide){
   if(version!=2 || flags)return fail(s,2);
  }else if(NES_PATTERN_RAM){""").replace("s->generation=(uint16_t)gen;","s->wide=wide;s->generation=(uint16_t)gen;")
    s=s.replace("||s->ntiles||","||").replace("bitmap","directory")
    s=s.replace("Called only for an aligned half-word whose eight OBJ kind bits are set.",
                "Check all eight tags before hinting an aligned physical page.")
    s=s.replace("(v>>bits[kind])","(v>>(bits[kind]+(s->wide && (kind==2||kind==3)?2:0)))")
    s=between(s,"   case 3:","   case 4:",part(w,"   case 3:","   case 4:"))
    s=re.sub(r"require_tile\(s,[^;]*\);","",s)
    s=s.replace(" if(kind==6 && (index",r""" if(s->wide){
  if(kind==7 && (index&0x1ff8)==0x1e00){
   unsigned start=((index&7)<<8)|((v>>54)&255);
   if(s->state!=NES_NATIVE165_RECEIVING || s->next_kind || gen!=s->generation ||
      v>>62 || start!=s->at[0] || start+3>s->counts[0])return fail(s,36);
   for(int j=36;j>=0;j-=18){
    unsigned cell=v>>j;
    int id=intern(s,cell,1);if(id<0)return fail(s,34);
    s->maps[s->at[0]++]=(uint16_t)(((cell>>16)<<14)|id);
   }
   s->records+=3;return true;
  }
  if(kind==0||kind==6)return fail(s,36);
 }
 if(kind==6 && (index""")
    s=s.replace("if(k==1||k==5||n<2)","if((s->wide&&!k)||k==1||k==5||n<2)")
    s=s.replace("if(!restore650(","if(s->wide)return fail(s,36);\n   if(!restore650(")
    s=s.replace("s->missing=0;","").replace("||s->missing","")
    assert "require_tile" not in s and "s->wide=wide" in s
    (OUT/"nes_native165.c").write_text('#pragma GCC optimize ("Oz")\n'+s)
    harness=(ROOT/"tests/nes-functional/exrom1094_arm.c").read_text()
    harness=harness.replace("uint8_t nes_board_id;","uint8_t nes_board_id;uint32_t nes_cart_bytes;")
    harness=harness.replace("nes_board_id=0x8c;","nes_board_id=token?token:0x8c;nes_cart_bytes=length?length:0x200000;")
    harness=harness.replace("return 999;", "if(mode==7)return frame.obj_page_plus_one964;\n return 999;")
    (OUT/"shared.c").write_text(harness)
    for mode in ("debug","release"):
        link=OUT/mode/"link"
        shutil.copytree(SRC.parent/mode/"link",link,dirs_exist_ok=True)
        for f in FILES+["nes_plan_service200.c"]:shutil.copyfile(OUT/f,link/"src"/f)
        for f in (link/"src").glob("nes_*.c"):f.touch()
    legacy=OUT/"legacy"
    legacy.mkdir(exist_ok=True)
    for f in FILES+["nes_native_video165.h","nes_resident211.h","nes_trace166.h"]:
        shutil.copyfile(ARM/f,legacy/f)
    shutil.copyfile(PREV/"crc.S",legacy/"crc.S")
    shutil.copyfile(OUT/"shared.c",legacy/"shared.c")
    wide.OUT=legacy
    wide.build(legacy/"shared.c")
    wide.OUT=OUT
    wide.build(OUT/"shared.c")


if __name__=="__main__":generate()
