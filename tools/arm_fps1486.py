# SPDX-License-Identifier: MIT
"""Pair the wide raw sender with the three remapping receivers."""
from arm_fps1485 import OUT as PRIOR,edit,copytree,copyfile,patch,review
import sys,json
OUT=PRIOR.parent/'nes-window1486'
WIDE={124,137,139,150,151,152,153,158,162,167,177,178,179,180}

def prepare():
    dst=OUT/'fixed'
    ids=json.loads((PRIOR/'fixed/selectors.json').read_bytes())
    assert {int(i) for i,v in ids.items() if v in ('v47','mn4','m36')}==WIDE
    for m in ('release','debug'):
        src=dst/m/'link/src'
        base=PRIOR/'fixed'/m/'link'
        if not src.exists():copytree(base,src.parent)
        for name in ('nes_checkpoint112.c','nes_runtime_board165.inc','nes_planner211.c','nes_native_sink165.c','nes_resident211.h'):
            copyfile(base/'src'/name,src/name)
        if m=='debug':
            edit(src/'nes_checkpoint112.c',('1485','1486',2))
            edit(src/'nes_runtime_board165.inc',('buf[1]=1485;', 'buf[1]=1486;'))
            (src/'nes_h1_stm32.c').touch()
        planner=src/'nes_planner211.c'
        old=planner.read_text()
        edit(src/'nes_resident211.h',('#define NES_RESIDENT211_H',
             '''#define NES_RESIDENT211_H
unsigned nes_wide1486(void);'''))
        edit(planner,
             (old[old.index(' /* A size hint from a displayed predecessor'):old.index(' /* Keep only the old map;')],''),
             (old[old.index(' if(nes_board_id==0xb4 || nes_board_id==0x7c'):old.index('for(unsigned i=0;i<224;i++)',old.index(' if(nes_board_id==0xb4 || nes_board_id==0x7c'))],
             ' if(!wave && nes_wide1486())'),
             (old[old.index('  /* No previous map offer here.'):old.index('   /* Free a physical row')],
              '''  /* Fold flat lines even in mixed waves. For legacy receivers
   * keep at least two slots on multi-row frames to avoid repeated clears. */
  if(!wave && raw_count>=2){
   unsigned mask=0;
   for(unsigned n=2;n<raw_count;n++){mask|=flat1473&-flat1473;flat1473&=flat1473-1;}
   flat1473=mask;
  }
  if(flat1473){
'''),
             (old[old.index('   /* Keep two packed rows'):old.index('   unsigned blank1475=')],''))
        edit(src/'nes_native_sink165.c',('\nextern uint8_t nes_board_id;', '''
extern uint8_t nes_board_id;
/* Only enable VMAIN row remapping on the matching receiver images. */
unsigned nes_wide1486(void){
 unsigned id=nes_board_id;
 return id==124 || id==137 || id==139 || id-150<=3 || id==158 ||
        id==162 || id==167 || id-177<=3;
}'''),('  if(p->patch_count && p->patch_count<=2){','''  if(p->patch_count>=3 && nes_wide1486()){
   /* VMAIN mode 3 maps a contiguous row of 128 words to all 32
    * tile columns. Include plane pair 3 for the opaque color bit. */
   uint8_t *out=(uint8_t *)p->bg_keys+4096;packed=0;
   for(unsigned row=0;row<p->patch_count;row++)for(unsigned tile=0;tile<32;tile++)
    for(unsigned plane=0;plane<4;plane++){
     memcpy(out+packed,p->patch.chr+tile*64+plane*16+row*2,2);packed+=2;
    }
   raw=out;
  }else if(p->patch_count && p->patch_count<=2){'''))
    copyfile(PRIOR/'fixed/selectors.json',dst/'selectors.json')

if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
