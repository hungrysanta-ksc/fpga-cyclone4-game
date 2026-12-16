  if(direct1275){
   /* No BG descriptors on this path. Keys are unneeded by OBJ and are
    * cleared before raw conversion. Preserve each row's original callbacks,
    * both pages, attributes, full raster and independent receiver checks. */
   unsigned base1275=(s->rows[first[g]]>>3)*33;
   unsigned col1275=column225(s->raster[first[g]]);
   for(unsigned i=0;i<33;i++){
    unsigned cell=s->maps[base1275+i],tag=cell&16383u;
    if(tag>=s->ntiles)return fail(p,6);
    uint16_t slot;
    memcpy(&slot,(uint8_t *)p->bg_keys+2*tag,2);
    if(!slot)return fail(p,6);
    unsigned mask=1u<<(slot&7);
    uint8_t *used=resident->used+(slot>>3);
    if(!(*used&mask)){
     *used|=mask;
     resident->hits++;
     if(p->bg_count<=slot)p->bg_count=slot+1;
    }
    unsigned c=(col1275+i)&63;
    map_word185(p,((c/32)*1024+g*32+c%32)*2,0x2000|((cell>>14)<<10)|slot);
   }
   goto row549_done;
  }
