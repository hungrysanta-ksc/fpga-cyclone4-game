# SPDX-License-Identifier: MIT
"""Earlier terminal tile plan for the shared ARM path."""
from prepare_fps1391 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1390',key+b'1391')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        if root.name!='control':
            # With no outstanding plans, all slots are final here. Only
            # advance a complete single batch. FPGA still checks END and drain.
            edit(s/'nes_native_runtime165.c',
                 ('return !s->video->scroll_issued || p->sent ||','return p->sent ||'))
        if root.name not in ('arm01','control'):
            edit(s/'nes_planner211.c',
                 ('/* The captured line_v','''/* An exact comparison on the warm path avoids a call per
 * unchanged cell. The slow path retains the full row and column masks. */
static inline __attribute__((always_inline)) void warm1391(struct nes_native_video165 *p,unsigned at,unsigned word){
 uint16_t old;
 memcpy(&old,p->map+at,2);
 if(old!=(uint16_t)word)map_word185(p,at,word);
}
/* The captured line_v'''),
                 ('map_word185(p,((c/32)*1024+row1309*32+c%32)*2,0x2000','warm1391(p,((c/32)*1024+row1309*32+c%32)*2,0x2000'),
                 ('map_word185(p,a*2,slot','warm1391(p,a*2,slot'))
        if root.name not in ('control','arm01','arm03'):
            pl=s/'nes_planner211.c'
            text=pl.read_text()
            # The old 33-cell copy loop was more expensive than warm
            # per-cell lookup on aligned rows, and could not handle direct.
            prior=text[text.index('  /* Exact reuse only'):text.index('  unsigned map_base=')]
            edit(pl,(prior,''),
                 ('uint32_t reusable474=0;unsigned reused474=0;', 'unsigned prior1391=32;'),
                 ('  if(direct1275){','''  /* Only consecutive, fully aligned, identity rows. Compare
   * committed tags AND attributes, and require the same palette bank.
   * The prior row has already validated and pinned its slots. A plane
   * boundary, wrap or gap uses its actual destination row. */
  if(width1306==32 && !s->counts[3]){
   unsigned h=prior1391;
   prior1391=g;
   if(h<32 && bank[h]==bank[g] &&
      !memcmp(s->maps+(s->rows[first[g]]>>3)*33,s->maps+(s->rows[first[h]]>>3)*33,64)){
    unsigned old=(h+origin+(h>=gap1378))&31;
    uint8_t *dest=p->map+row1309*64, *src=p->map+old*64;
    if(memcmp(dest,src,64)){
     memcpy(dest,src,64);
     p->map_dirty|=UINT32_C(1)<<row1309;
    }
    nes_cost474_reused++;
    goto row549_done;
   }
  }else prior1391=32;
  if(direct1275){'''))
        if root.name in ('arm05','arm06','arm07'):
            edit(s/'nes_native165.c',('uint8_t depth[224]={0};','''uint8_t depth[224]={0};
 /* Eight-line sprites can only overlap starts in two adjacent
  * eight-line buckets. Include the wrap from signed -7..-1.
  * Charge every possible palette and every mask bit. Where the
  * bound is inconclusive use the original exact preflight. */
 for(unsigned i=0;i<s->counts[2];i++)
  depth[(s->objects[i]>>16)&63]++;
 unsigned j=0;
 while(j<64 && (depth[j]+depth[(j+1)&63])*palettes<=32)j++;
 if(j==64)return false;
 memset(depth,0,64);'''))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
