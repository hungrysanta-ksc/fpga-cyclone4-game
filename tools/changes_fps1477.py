# SPDX-License-Identifier: MIT
"""Prime offscreen map cells only while their row is already being sent."""
from prepare_boards1311 import edit

def apply(src,trial):
    planner=src/'nes_planner211.c'
    sink=src/'nes_native_sink165.c'
    edit(sink,('same&&(!r->map_upload || (p->objects && p->objects<=112/4))&&s->displayed','same&&s->displayed'))
    if trial in ('reuse','release1477'):
        edit(sink,('section==5 || nes_board_id==0xa7 || !data','section==5 || section==2 || nes_board_id==0xa7 || !data'))
    if trial=='reuse':return
    assert trial in ('prime','paired','release1477','dense')
    body='''row549_done:
 /* Prime the hidden 31 cells opposite visible cells 1..31.
  * Both edge cells 0 and 32 stay independent. Any translated edge is
  * written below, and future exposures still compare the actual word. */
 uint32_t pair1477=(uint32_t)p->map_dirty & (uint32_t)(p->map_dirty>>32);
 if(width1306==33 && !compact1158 && (pair1477 & (1u<<row1309)) &&
    __builtin_popcount(pair1477)>=8){
  /* A refreshed pair can also be primed after a scene change. Never
   * allow a strip to omit a column that was touched by this copy. */
  nes_changes1278=UINT32_MAX;
  unsigned start=p->hofs[first[g]]>>3;
  for(unsigned i=1;i<32;i++){
   unsigned c=(start+i)&63;
   unsigned a=2*((c>>5)*1024+row1309*32+(c&31));
   memcpy(p->map+(a^2048),p->map+a,2);
  }
 }
'''
    if trial=='prime':
        body=body[:body.index(' uint32_t pair1477')] + ' if(!inherit && width1306==33 && !compact1158){\n' + body[body.index('  unsigned start='):]
    elif trial!='dense':
        body=body[:body.index(' uint32_t pair1477')] + """ if(width1306==33 && !compact1158 &&
    ((uint32_t)p->map_dirty & (uint32_t)(p->map_dirty>>32) & (1u<<row1309))){
""" + body[body.index('  /* A refreshed'):]
    edit(planner,('row549_done:\n',body))
