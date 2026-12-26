# SPDX-License-Identifier: MIT
"""Keep the synchronized cold start. Benchmark shared producer and map timing."""
from prepare_fps1406 import OUT,PREVIOUS,edit,sys,shutil

def prepare(root):
    # All controls keep the 1404 consumer and the ROM counter fix.
    trial=root.name
    assert trial in ('control','bg','map','both','hits','full','fast','select','flow','pace','third','pages')
    bg=trial in ('bg','both','full','fast')
    maps=trial in ('map','both','full')
    hits=trial in ('hits','full','fast')
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(PREVIOUS/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1404',key+b'1406')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        # A held core may legitimately report zero several times. Keep
        # the 5-tick cadence and require a second, larger nonzero sample.
        edit(s/'nes_runtime_board165.inc',
             ('if(native_first165){nes_run136.first=nes_run136.last;native_first165=false;}',
              'if(native_first165 || !nes_run136.first)nes_run136.first=nes_run136.last;\n native_first165=false;'))
        # Keep the lead packet at 15. A contiguous ordinary BG suffix
        # can use the last slot when 32 payload bytes are still free.
        if bg:edit(s/'nes_plan_service200.c',
             ('if(p->count<15 || !p->obj_start || q->kind==3)return true;',
              'if(p->count<15 || !p->obj_start || q->kind==3 || (p->count==15 && p->sent && p->bank_history==1 && p->obj_start==p->bytes && q->kind==0 && p->bytes<=208))return true;'))
        # A compact 15-record BG suffix can absorb a neighbouring
        # slot. Do not let an isolated 16th slot split the next run.
        if trial in ('select','flow','pace','third','pages'):
            edit(s/'nes_plan_service200.c',
                 ('if(p->bytes+n>240 && !flush(p))return false;', '''if(p->count==15 && p->obj_start && q->kind!=3){
  uint8_t *last=p->buffer+4+14*7;
  if(encoded[0]!=0x80 || q->slot!=1u+(last[3]|last[4]<<8)){
   if(!flush(p))return false;
  }
 }
 if(p->bytes+n>240 && !flush(p))return false;'''),
                 ('if(p->count<15 || !p->obj_start || q->kind==3)return true;',
                  'if(p->count<15 || !p->obj_start || q->kind==3 || (p->count==15 && p->sent && p->bank_history==1 && p->bytes==15*7 && q->kind==0 && p->buffer[4]==0x80))return true;'))
        if trial in ('flow','pace','third','pages'):
            # One idle opportunity on a long single-page tail. This is
            # a row boundary, not a DMA receipt or final ACK.
            edit(s/'nes_native_sink165.c',('if(early==2 && !adjacent)return true;','''if(early==2 && !adjacent)return true;
  if(!early && !(mask>>32) && count==3 && first==6u+s->map_next &&
     s->plan && s->plan->window && s->plan->bank_history==1 && s->plan->sent>=4 &&
     !wait_map880(s->plan->window,1))return fail(s,5);'''))
        if trial=='pace':
            edit(s/'nes_native_sink165.c', ('!wait_map880(s->plan->window,1))return fail(s,5);\n  if(!packet(s,(early==1','!wait_map880(s->plan->window,9))return fail(s,5);\n  if(!packet(s,(early==1'))
        if trial in ('third','pages'):
            edit(s/'nes_native_sink165.c', ('first==6u+s->map_next','first==9u+s->map_next'))
        if maps or trial=='pages':edit(s/'nes_plan_service200.c',
             ('{*ready=(uint16_t)(p->window->sent-p->window->retired)<3;return nes_plan200_valid(p);}', '''{
  if(!nes_plan200_valid(p))return false;
  if(p->bank_history==1 && p->sink->map_pair683 && p->sink->serial>2 && p->sink->map_next<12)
   return nes_window532_room(p->window,ready);
  *ready=(uint16_t)(p->window->sent-p->window->retired)<3;return true;
 }'''))
        if trial=='pages':
            edit(s/'nes_plan_service200.c',('p->sink->map_next<12)','p->sink->map_next<12 && long_page1283(p))'))
        # Defer sparse suffixes until the normal final map flush when
        # the small first tile batch can close without another map poll.
        if maps:edit(s/'nes_native_sink165.c',('if(!final && s->map_next && s->map_next<32', '''if(!final && s->plan->bank_history==1 && !s->plan->sent && s->plan->count<=2 && !(mask&0xfffff))return true;
 if(!final && s->map_next && s->map_next<32'''))
        # Only the first use of an ordinary BG tag reaches this point.
        # A marked entry is invisible to retained lookups, and subsequent
        # occurrences use the per-frame hdma directory. With exceptions
        # use the complete exact-key path, even on a matching tag.
        # Clear the old scratch key for exact lookups colliding with
        # this retained hash chain. Normal BG keys are always nonzero.
        if hits:edit(s/'nes_resident211.c',('static bool ordinary(', '''unsigned nes_hit1406(struct nes_resident211 *r,struct nes_native_video165 *v,unsigned tag){
 unsigned i=find221(r,v,tag,0,false,1,1024);
 if(i==1024 || !bit(r->resident[r->target],i))return 0;
 set(r->used,i);v->bg_keys[i]=0;r->hits++;
 if(v->bg_count<=i)v->bg_count=i+1;
 return i;
}
static bool ordinary('''))
        if hits:edit(s/'nes_planner211.c',('  /*484 All40', '''  extern unsigned nes_hit1406(struct nes_resident211 *,struct nes_native_video165 *,unsigned);
  if(!s->counts[3] && !s->dirty_chr && resident->serial>2 && (slot=nes_hit1406(resident,p,s->physical[tag]))){
   cached=slot;memcpy(entry,&cached,2);
  }else{
  /*484 All40'''),('if(!((exceptional>>x)&1)){cached=slot;memcpy(entry,&cached,2);}', 'if(!((exceptional>>x)&1)){cached=slot;memcpy(entry,&cached,2);}\n  }'))
        edit(s/'memory.c',('load_dspx: unknown core (%02x)!','DSP? %02x'),('Could not read %s: error %d','Read %s err%d'),('SRAM skip 512B header','SRAM +512'))
        (s/'memory.c').touch()
        edit(s/'main.c',('RESET requested by SNES','SNES reset'),('Set autoboot ROM: %s','Autoboot %s'),('PAIR MODE ENGAGED!','PAIR'))
        # Shorter UART messages. Preserve format fields and storage names.
        edit(s/'fpga.c',('no response from FPGA trying to initiate configuration!', 'FPGA config timeout'),
             ('FPGA failed to configure after %d tries.', 'FPGA config failed x%d'))
        edit(s/'main.c',('Selected name from recent: %s','Recent %s'),('Set autoboot from favorite: %s','Autoboot fav %s'))
        (s/'fpga.c').touch()
        (s/'main.c').touch()
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':prepare(OUT/sys.argv[1])
