/* SPDX-License-Identifier: MIT
 * Only the target bank's final ACK can authorize this projection.
 * This is a read-only probe. A miss must not evict or partially mark slots.
 * Slot zero has already been emitted, and ordinary BG tags are unique in
 * the receiver's physical directory. OBJ has a disjoint slot namespace. */
bool nes_project1275(const struct nes_native165 *s,struct nes_native_video165 *v,
                     struct nes_resident211 *r){
 if(!r->displayed || r->serial<=2 || r->target==r->active ||
    s->counts[3] || s->dirty_chr || s->counts[5]!=32 || s->patch_count>2)
  return false;
 for(unsigned i=0;i<s->ntiles;i++){
  unsigned slot=0;
  if(s->usage[i>>2]&(1u<<(2*(i&3)))){
   slot=find221(r,v,s->physical[i],0,false,1,1024);
   if(slot==1024 || !bit(r->resident[r->target],slot))return false;
  }
  uint16_t tmp=(uint16_t)slot;
  memcpy((uint8_t *)v->bg_keys+2*i,&tmp,2);
 }
 return true;
}
