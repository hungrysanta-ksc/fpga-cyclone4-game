"""Build the wide-only ARM candidate. No production image is changed."""
import subprocess
from pathlib import Path
from prepare_exrom1094 import ARM, ROOT, OUT, emit, copyfile


def between(s,a,b,v):
    i=s.index(a)
    return s[:i]+v+s[s.index(b,i):]


def generate():
    # Thumb ADR uses a word-aligned PC. Match the 1092 production placement
    # even when this small test links crc.o after different objects.
    emit(ARM/"crc.S",(".section .text",".section .text\n        .balign 4"))
    for f in ("nes_native_video165.h","nes_resident211.h","nes_trace166.h"):
        copyfile(ARM/f,OUT/f)
    emit(ARM/"nes_native165.h",
         ("struct nes_native165_tile tiles[512];","uint16_t physical[512]; uint8_t usage[128];"),
         ("uint8_t required[2048]","uint16_t directory[1024]"))
    emit(ARM/"nes_plan191.h",("uint16_t alt[8];","uint16_t alt[8];uint8_t alt_valid;"),
         ("0xffff means base tag.","alt_valid identifies even tag 0xffff."))
    emit(ARM/"nes_plan_wire199.h",("||q->tag>16383",""),
         ("""uint8_t am=0;for(unsigned i=0;i<8;i++){
  if(q->alt[i]!=UINT16_MAX){if(q->alt[i]>16383)return 0;am|=(uint8_t)(1u<<i);}
 }""","uint8_t am=q->alt_valid;"))
    emit(ARM/"nes_resident211.c",("q->tag>=16384||","(!q->kind && q->tag==UINT16_MAX)||q->alt_valid||"),
         ("q->mask<<14","q->mask<<16"))
    # A compact reference lives for one scene only. The resident index receives
    # physical keys before comparison, even if an ID recurs on a later scene.
    s=(ARM/"nes_native165.c").read_text()
    s=between(s,"/* Called only for an aligned","static bool logical_record",r"""
static int intern(struct nes_native165 *s,uint16_t tag,unsigned kind){
 unsigned h=(tag*UINT32_C(0x9e3779b1))>>22;
 for(;;h=(h+1)&1023){
  unsigned id=s->directory[h];
  if(!id){
   if(s->ntiles>=512)return -1;
   id=++s->ntiles;s->directory[h]=id;s->physical[id-1]=tag;
  }
  if(s->physical[--id]==tag){
   s->usage[id>>2]|=(uint8_t)(kind<<((id&3)*2));
   return (int)id;
  }
 }
}
""")
    s=s.replace("-0x2234","-0x2236").replace("||s->ntiles||","||!s->ntiles||")
    s=s.replace("if(!finish_tiles1023(s))return fail(s,34);","/* directory expires here, physical and usage survive */")
    s=s.replace("{16,8,50,33,53,6}","{18,8,52,35,53,6}")
    s=between(s,"   case 0:s->maps","   case 1:",r"""   case 0:{
    int id=intern(s,(uint16_t)v,1);if(id<0)return fail(s,34);
    s->maps[index]=(uint16_t)(((v>>16)<<14)|id);break;
   }
""")
    s=between(s,"   case 2:s->objects","   case 4:",r"""   case 2:{
    int id=intern(s,(v&8191)|((v>>49)<<13),2);if(id<0)return fail(s,34);
    s->objects[index]=(v&UINT64_C(0x1ffffffffe000))|id;break;
   }
   case 3:{
    if(((v>>6)&8191)>=7392)return fail(s,11);
    int id=intern(s,v>>19,1);if(id<0)return fail(s,34);
    s->exceptions[index]=(unsigned)(v&0x7ffff)|((unsigned)id<<19);break;
   }
""")
    s=between(s," if(kind==6 && (index"," if(kind==7 && (index",r""" if(kind==7 && (index&0x1ff8)==0x1e00){
  unsigned start=((index&7)<<8)|((v>>54)&255);
  if(v>>62 || start!=s->at[0] || start+3>s->counts[0])return fail(s,36);
  for(unsigned j=0;j<3;j++)
   if(!logical_record(s,0,gen,start+j,(v>>(36-18*j))&0x3ffff))return false;
  return true;
 }
 if(kind==0||kind==6)return fail(s,36);
""")
    s=between(s," if(kind==0&&(index"," if(kind!=7 || index","")
    s=s.replace("if(k==1||k==5||n<2)","if(k==0||k==1||k==5||n<2)")
    s=between(s,"/* Per-block map extent","bool nes_native165_packet","")
    s=between(s,"  if(tag==65535){","  unsigned width=","  if(tag==65535)return fail(s,36);\n")
    (OUT/"nes_native165.c").write_text(s)
    s=(ARM/"nes_planner211.c").read_text()
    s=between(s,"static const struct nes_native165_tile","static bool patched",r"""static bool tile(const struct nes_native165 *s,unsigned id,unsigned kind){
 return id<s->ntiles && (s->usage[id>>2] & (kind<<((id&3)*2)));
}
""")
    s=between(s," /*2031 receiver"," unsigned palettes="," if(!s->ntiles)return fail(p,6);\n")
    s=s.replace("q.tag=(uint16_t)tag;","q.tag=s->physical[tag];")
    s=s.replace("q.alt[fine(s,y,0,false)]=(uint16_t)low_tag;","unsigned dest=fine(s,y,0,false);q.alt[dest]=s->physical[low_tag];q.alt_valid|=1u<<dest;")
    (OUT/"nes_planner211.c").write_text(s)


def build(harness=ROOT/"tests/nes-functional/exrom1094_arm.c"):
    gcc=next((ROOT.parent/".tools/arm-gnu-toolchain-13.3.rel1").rglob("arm-none-eabi-gcc.exe"))
    if Path("V:/").exists():raise RuntimeError("build drive occupied")
    subprocess.run(["subst","V:",gcc.parents[1]],check=True)
    gcc=Path("V:/bin/arm-none-eabi-gcc.exe")
    run=lambda cmd: subprocess.run(cmd,cwd=OUT,check=True,capture_output=True,text=True,errors="replace").stdout
    try:
        run([gcc,"-mcpu=cortex-m4","-mthumb","-Oz","-ffunction-sections","-fdata-sections","-nostartfiles","-Wl,--gc-sections,-Ttext=0x8000000,-Tdata=0x20000000,-e,step","-I.", "-I"+str(ARM),
             harness,"nes_native165.c","nes_planner211.c","nes_resident211.c",ARM/"nes_rom_spi.c","crc.S","-o","wide.elf"])
        run([gcc.with_name("arm-none-eabi-objcopy.exe"),"-O","binary","-j",".data","wide.elf","sram.bin"])
        for tool,args in [("objcopy",["-O","binary","-j",".text","-j",".rodata","wide.elf","wide.bin"]),("nm",["wide.elf"])]:
            res=run([gcc.with_name(f"arm-none-eabi-{tool}.exe"),*args])
            if tool=="nm":(OUT/"wide.sym").write_text(res)
    except subprocess.CalledProcessError as e:
        print(e.stderr[:2000])
        raise
    finally:
        subprocess.run(["subst","V:","/D"],check=True)


if __name__=="__main__":
    generate()
    build()
