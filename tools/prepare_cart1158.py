"""Compact identical MMC5 background rows on map pressure before BEGIN offers."""
from prepare_cart1157 import OUT as PRIOR,CARTS,GAMES,rom,ROOT,copytree,edit
OUT=PRIOR.with_name('nes-cart1158')
BOARD=OUT/'m5z'
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    for f in (link/'src').glob('nes_*.c'):
        f.write_bytes(f.read_bytes().replace(b'debug1157',b'debug1158').replace(b'DEBUG1157',b'DEBUG1158').replace(b'edition=1157',b'edition=1158'))
        f.touch()

    edit(link/'src/nes_planner211.c',
         (' unsigned prior_fine=8;', ' bool compact1158=false;\nretry1158:\n groups=0;\n unsigned prior_fine=8;'),
         ('  prior_fine=fy;\n  if(split){if(groups==32u-backdrop_used)return fail(p,5);', '''  /* No slot, plan or map offer has left the planner yet. Only on
   * overflow, share identical identity rows in this committed frame.
   * Keep fine Y and fine X per line. Never extend a range over a gap:
   * the exceptional plane builder scans every line between first/end. */
  if(compact1158 && !(special_maps & (UINT32_C(1)<<g))){
   unsigned h=0;
   for(;h<groups;h++){
    unsigned other=s->rows[first[h]]>>3;
    if(e==bank[h] && !(special_maps & (UINT32_C(1)<<other)) &&
       (other==g || !memcmp(s->maps+other*33,s->maps+g*33,66)))break;
   }
   if(h<groups){
    p->hofs[y]=(uint16_t)(column225(s->raster[first[h]])*8+((s->raster[y]>>30)&7));
    p->vofs[y]=(uint16_t)((h*8+fy-y-1)&1023);
    prior_fine=8;
    continue;
   }
   split=true;
  }
  if(compact1158 && prior_fine<8 && g!=(s->rows[y-1]>>3))split=true;
  prior_fine=fy;
  if(split){if(groups==32u-backdrop_used){
   if(nes_board_id!=0xb7 || compact1158)return fail(p,5);
   compact1158=true;goto retry1158;
  }'''))
    if mode=='debug':
        edit(link/'src/nes_runtime_board165.inc',('buf[1]=1157;', 'buf[1]=1158;'))
if __name__=='__main__':
    copytree(PRIOR/"m5z",BOARD,dirs_exist_ok=True)
    for mode in ('debug','release'):arm(mode)
