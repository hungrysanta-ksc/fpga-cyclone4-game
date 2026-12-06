"""Reuse exact adjacent BG maps on the 256 KiB Bandai EEPROM board."""
from play_cart1143 import OUT,PRIOR,copytree
from prepare_cart1129 import edit
def board():
    b=OUT/'fixed'/'b16e'
    copytree(PRIOR/'b16e',b,dirs_exist_ok=True)
    edit(b/'nes_native_compact181.sv',
      ("different || !previous_valid || row_fine==0 || row_fine!=last_fine+3'd1","different || !previous_valid"),
      ("row_fine,last_fine;", "row_fine;"),
      ("last_fine<=0;", ""),("last_fine<=row_fine;", ""))
def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_planner211.c',
      (' for(unsigned i=0;i<s->counts[3];i++){\n  unsigned v=s->exceptions[i];if(',''' uint32_t special_maps=0;
 for(unsigned i=0;i<s->counts[3];i++){
  unsigned v=s->exceptions[i];if('''),
      ('  for(unsigned j=0;j<i;j++)if(((s->exceptions[j]', '''  special_maps|=UINT32_C(1)<<(s->rows[((v>>6)&8191)/33]>>3);
  for(unsigned j=0;j<i;j++)if(((s->exceptions[j]'''),
      ('  prior_fine=fy;', '''  /* All 33 tags and attributes agree. A repeated fine Y is safe only
   * on identity maps. Reject reuse for the entire map if any of its
   * lines needs an alternate plane, including a later line. */
  if(nes_board_id==0xaa && prior_fine<8 && !(special_maps&(UINT32_C(1)<<g)) &&
     g==(s->rows[y-1]>>3) && e==bank[groups-1] &&
     column225(s->raster[y])==column225(s->raster[first[groups-1]]))split=false;
  prior_fine=fy;'''))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1142',b'debug1143').replace(b'DEBUG1142',b'DEBUG1143').replace(b'edition=1142',b'edition=1143'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
