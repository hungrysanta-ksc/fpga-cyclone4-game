# SPDX-License-Identifier: MIT
"""Debug-only selectable TMNT targets. Retail and all installed data stay untouched."""
from arm_fps1486 import OUT as PRIOR,copytree,copyfile,edit
from nes_library1458 import rom
import json
OUT=PRIOR.parent/'nes-window1487'
TARGETS={162:0x1f590c8c,152:0xdbb3bc30,124:0xa86bdda9}

def prepare():
    root=OUT/'fixed'
    src=root/'debug/link/src'
    base=PRIOR/'fixed/debug/link'
    if not src.exists():copytree(base,src.parent)
    for file in ('nes_menu_diagnostic.c','nes_h1_stm32.c','nes_checkpoint112.c','nes_runtime_board165.inc','nes_native_runtime165.c'):
        copyfile(base/'src'/file,src/file)
    ids=json.loads((PRIOR/'fixed/selectors.json').read_bytes())
    selected={str(i):ids[str(i)] for i in TARGETS}
    (root/'selectors.json').write_text(json.dumps(selected,indent=2))
    edit(src/'nes_checkpoint112.c',('1486','1487',2))
    edit(src/'nes_runtime_board165.inc',('buf[1]=1486;', 'buf[1]=1487;'))
    menu=src/'nes_menu_diagnostic.c'
    old=menu.read_text()
    rows=[]
    for i,key in TARGETS.items():
        data=rom(key).read_bytes()
        assert data[:4]==b'NES\x1a' and len(data)==16+16384*data[4]+8192*data[5] and not data[6]&6
        header=','.join(str(v) for v in data[:16])
        rows.append(f' {{{{{header}}},{i},"{selected[str(i)]}",{len(data)}u,0x{key:08x}u}},')
    profile='''/* Probe manifest only. Recheck full content before configuring the FPGA. */
static const struct target1487 {
 uint8_t header[16],id;
 char board[4];
 uint32_t size,crc;
} targets1487[]={
'''+ '\n'.join(rows)+'''
};
static char nes_board_file[sizeof "/sd2snes/nes-chrrom.bi3"];
static const struct target1487 *match1487(const uint8_t *h,uint32_t size){
 for(unsigned i=0;i<sizeof targets1487/sizeof *targets1487;i++)
  if(size==targets1487[i].size && !memcmp(h,targets1487[i].header,16))return targets1487+i;
 return NULL;
}
unsigned nes_image_id(const uint8_t h[16],uint32_t size){
 const struct target1487 *t=match1487(h,size);
 return t?t->id:0;
}
unsigned target_crc1487(unsigned id,unsigned crc){
 for(unsigned i=0;i<sizeof targets1487/sizeof *targets1487;i++)
  if(targets1487[i].id==id && targets1487[i].crc==crc)return 1;
 return 0;
}
'''
    edit(menu,(old[old.index('static const char boards[]'):old.index('/* Directory scanning')],profile),
         (old[old.index('   id=read_cart_profile'):old.index('    snprintf(nes_board_file')],'''   const struct target1487 *t=match1487(header,f_size(&file));
   if(t){
    id=t->id;
    nes_prg_bytes=(unsigned)header[4]*16384;
    nes_nr_vertical=header[6]&1u;
    nes_ux_config=nes_cn_direct=nes_cart_battery=nes_trainer=0;
    nes_cart_bytes=t->size-16;
    const char *board=t->board;
'''))
    host=src/'nes_h1_stm32.c'
    old=host.read_text()
    start=old.index(' if(nes_board_id==0x81 && header[6]==0')
    edit(host,(old[start:old.index(' if(ff3_next_slot){',start)],''' extern unsigned target_crc1487(unsigned,unsigned);
 if(!target_crc1487(nes_board_id,expected_crc)){r->result=NES_MCU_LOAD_HEADER;goto cleanup;}
'''))
    runtime=src/'nes_native_runtime165.c'
    old=runtime.read_text()
    # 392..487 density totals, 488..739 nibbles, 740..751 previous bin totals.
    # Header 0..288 is scratch until the final report writer.
    helper='''static __attribute__((noinline)) unsigned density1487(const uint8_t *oam,unsigned objects){
 uint8_t *grid=(uint8_t *)ptrcache;
 memset(grid,0,17*17);
 unsigned peak=0;
 for(unsigned i=0;i<objects;i++,oam+=4){
  unsigned y=(uint8_t)(oam[1]+7);
  if(y>=231)continue;
  unsigned at=(y>>4)*17+(oam[0]>>4);
  for(unsigned j=0;j<=17;j+=17)for(unsigned k=0;k<2;k++){
   unsigned v=++grid[at+j+k];
   if(v>peak)peak=v;
  }
 }
 return peak>=30?15:peak>>1;
}
'''
    report='''    /* One bucket per ACK, with 32x32 windows every 16 pixels.
     * Represents 8x8 OAM fragments, not semantic actor counts. */
    unsigned index=density1487(s->video->oam,s->video->objects);
    unsigned frame=s->frames-1;
    if(frame<2016)((uint8_t *)(ptrcache+488))[frame>>1]|=index<<(4*(frame&1));
    uint32_t *stat=ptrcache+392+6*index;
    unsigned writes=nes_budget210.bins[slot][B210_REUSE_PLAN];
    stat[0]++;stat[1]+=s->video->objects;
    stat[2]+=writes-ptrcache[740+slot];ptrcache[740+slot]=writes;
    stat[3]+=(committed950-prev)>>8;
    stat[4]+=(cost_mark471-committed950)>>8;
    stat[5]+=(now-cost_mark471)>>8;
'''
    edit(runtime,('bool nes_runtime165_step(',helper+'bool nes_runtime165_step('),
         ('  unsigned hx=s->video->hofs[112],vy=s->video->vofs[112];',''),
         (old[old.index('    unsigned second=nes_budget210.frame_start'):old.index('    unsigned rows=__builtin_popcountll(s->resident->map_upload);')],report),
         (old[old.index('    bool largest=rows>'):old.index('     uint8_t rx[16]={0};',old.index('    bool largest=rows>'))],
          '''    if(longest){
     uint64_t d=s->video->map_dirty;
     uint32_t flags=__builtin_popcount((uint32_t)d & (uint32_t)(d>>32));
'''),
         (old[old.index('     if(largest){'):old.index('     if(longest){',old.index('     if(largest){'))],''))
    host.touch()
if __name__=='__main__':prepare()
