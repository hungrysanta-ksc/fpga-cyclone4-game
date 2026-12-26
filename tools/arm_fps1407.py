# SPDX-License-Identifier: MIT
"""Keep the synchronized cold start. Isolate retained background slot lookups."""
from prepare_fps1407 import OUT,PREVIOUS,edit,sys,shutil

def prepare(root):
    trial=root.name
    assert trial in ('control','reuse','plain','lazy','early','single')
    hits=trial=='reuse'
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(PREVIOUS/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1406',key+b'1407')
                assert d!=f.read_bytes()
                f.write_bytes(d)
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
        if trial in ('plain','lazy','early','single'):
            # Only the first use of a logical BG tag misses the frame-local
            # HDMA directory. Without exceptions it has a unique exact key.
            edit(s/'nes_planner211.c',
                ('resident,p,0,&q)', 'resident,p,0,&q,false)'),
                ('resident,p,key,&q)', 'resident,p,key,&q,!s->counts[3] && resident->serial>2)'),
                ('masks[e]<<14),&q)', 'masks[e]<<14),&q,false)'))
            edit(s/'nes_resident211.h',('uint64_t,struct nes_plan191 *);','uint64_t,struct nes_plan191 *,bool);'))
            edit(s/'nes_resident211.c',
                ('uint64_t exact,struct nes_plan191 *q){','uint64_t exact,struct nes_plan191 *q,bool plain){'),
                (' unsigned exact_slot=find221',' if(!plain){\n unsigned exact_slot=find221'),
                ('if(exact_slot!=stop)return exact_slot;', 'if(exact_slot!=stop)return exact_slot;\n }'),
                ('bool retain=ordinary(q);','bool retain=plain ? q->tag!=UINT16_MAX : ordinary(q);'))
            if trial in ('lazy','single'):
                # A used BG slot cannot be chosen by another retained lookup.
                # Only OBJ still needs the exact-key chains. BEGIN rebuilds
                # all chains before clearing the membership restriction.
                edit(s/'nes_resident211.c',
                    ('if(slot<occupied){','if(!plain && slot<occupied){'),
                    (' insert221(s,index,kind?', ' if(!plain)insert221(s,index,kind?'))
            if trial in ('early','single'):
                # Fail fast at the first missing destination tile, unless
                # partial projection can actually be committed. No map
                # offers, pinning or resident bits are changed here.
                edit(s/'nes_resident211.c',
                    (' bool holes=false;', ''' bool holes=false;
 bool partial=(uint32_t)(r->map_stale[r->target]>>32)==0xffffff &&
              (uint32_t)r->map_stale[r->target];'''),
                    ('{slot=0;holes=true;}','{if(!partial)return false;slot=0;holes=true;}'),
                    ('  if((uint32_t)(r->map_stale[r->target]>>32)!=0xffffff || !(uint32_t)r->map_stale[r->target])return false;', ''))
        # Common UART-only savings on both sides of the comparison.
        # Keep format arguments, menu text, paths and SD diagnostics intact.
        edit(s/'fileops.c',
             ('wrote less than expected - card full?', 'Short write, SD full?'),
             ('checking folder %s... res=%d','dir %s rc%d'),
             ('creating folder, res=%d','mkdir rc%d'),
             ('FATAL: could not create folder %s','mkdir failed %s'),
             ('FATAL: %s exists but is not a directory.','Not a dir: %s'))
        edit(s/'fpga.c', ('FPGA tries left %d','FPGA left %d'),
             ('FPGA config no response!', 'No FPGA reply'),
             ('FPGA no DONE; retry','Retry DONE'),
             ('DONE is stuck high!', 'DONE high'),
             ('sizeof(cfgware) = %d','cfg %d'),
             ('FPGA config failed x%d','FPGA fail x%d',2),
             ('FPGA config timeout','FPGA timeout'))
        if mode=='debug':edit(s/'snes.c', ('crc=%lx ok=%d ram=%d diff=%ld same=%ld unsaved=%ld',
                          'crc%lx ok%d r%d d%ld s%ld u%ld'))
        for f in s.glob('nes_*.c'):f.touch()
        for name in ('fileops.c','snes.c','fpga.c'):(s/name).touch()
        for name in ('nes_native_sink165.c','nes_plan_service200.c'):
            assert (s/name).read_bytes()==(PREVIOUS/mode/'link/src'/name).read_bytes()

if __name__=='__main__':prepare(OUT/sys.argv[1])
