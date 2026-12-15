/* SPDX-License-Identifier: MIT */
/* Full and direct share the transport's monotonic accept/retire counters.
 * $90 in the 65816 direct receiver starts a separate sequence at zero. */
static bool enter1248(struct nes_native_runtime165 *s){
 struct nes_sink_window184 *w=&cold1246.window;
 uint8_t ack[12];
 if(cold1246.generation!=2 || cold1246.bank!=1 || s->video->hdma_size<21 ||
    s->video->hdma[20])return false;
 /* Progress on an idle SEAL specifically means a checked 65816 re-entry.
  * Recheck all twelve bytes after every poll, including the final one. */
 unsigned budget=8192;
 while(!(w->status_flags&8)){
  if(!--budget || !nes_window184_drain(w,ack))return false;
 }
 uint8_t p[37]={2,5,0,0,2,0,0,0,2,0,0,0,21};
 memcpy(p+16,s->video->hdma,21);
 if(!nes_window184_enqueue(w,p,sizeof p)||!nes_window184_drain(w,ack))return false;
 origin1248=w->sent-1;
 s->transport=*w;
 recovering1246=false;
 return true;
}

/* Direct input has already been checked against the 2238 declaration.
 * Keep only the preceding scroll snapshot. No slot lookup on absent maps,
 * no synthetic display retirement when an ordinary packet is consumed. */
static bool direct1248(struct nes_native_runtime165 *s){
 struct nes_native165 *r=s->receiver;
 if(r->counts[0] || r->generation!=s->generation+1 || issue1229.rows ||
    (r->generation>3 && issue1229.source!=r->generation))
   return fail(s,NES_RUNTIME165_DISPLAY);
 uint64_t row=r->raster[0];
 uint16_t h=((row&31)|((row>>5)&32))*8+((row>>30)&7);
 memcpy(s->video->hdma+1,&h,2);
 memcpy(s->video->hdma+6,&h,2);
 s->generation=s->video->generation=s->sink.generation=r->generation;
 s->sink.serial=r->generation;
 s->sink.state=NES_SINK165_BUILD;
 nes_native165_consumed(r);
 return true;
}
