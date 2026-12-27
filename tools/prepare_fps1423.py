# SPDX-License-Identifier: MIT
"""ARM scheduling experiments on the same 1422 CHR capture and 65816 reader."""
from prepare_fps1422 import ARM as BASE,OUT as LAST,NAME,TREE,RTL,REPO,replace
import shutil,sys
OUT=LAST.parent/'nes-window1423'
ARM=OUT/'lead'

def build(key,mode):
    dst=OUT/key/mode/'link'
    shutil.copytree(BASE/mode/'link',dst)
    s=dst/'src'
    if mode=='debug':
        for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
            f=s/name
            data=f.read_bytes()
            for tag in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                data=data.replace(tag+b'1422',tag+b'1423')
            assert data!=f.read_bytes()
            f.write_bytes(data)
    sink=s/'nes_native_sink165.c'
    from telemetry_fps1423 import apply
    if mode=='debug':apply(s)
    # Isolate the 400 B OAM expansion from the scheduling of BG batches.
    if key in ('packed','mix','stable','plain'):
        replace(sink,'oam227(s,p->oam,p->objects || p->groups*8>=224)','oam227(s,p->oam)')
        replace(sink,'static bool oam227(struct nes_native_sink165 *s,const uint8_t *b,unsigned objects){',
                'static bool oam227(struct nes_native_sink165 *s,const uint8_t *b){')
        replace(sink,'if(!objects || different1393(b+112,b+116,396))','if(different1393(b+112,b+116,396))')
    if key in ('prime','mix','stable'):
        replace(s/'nes_plan_service200.c','(p->bank_history==1 && q->kind==0 && (',
                '(p->bank_history==1 && p->sent!=1 && q->kind==0 && (')
    if key in ('stable','plain','scroll'):
        planner=s/'nes_planner211.c'
        replace(planner,'retry1158:',""" bool wrap1423=!wave && !s->counts[3] && !s->patch_count && !s->counts[2] && !backdrop_used &&
     (s->counts[0]<=33 || !different1393(s->maps,s->maps+33,(s->counts[0]-33)*2));
retry1158:""")
        replace(planner,'prior_fine!=7 || fy || wave || s->counts[3] || s->patch_count || s->counts[2] || backdrop_used',
                'prior_fine!=7 || fy || !wrap1423')
    if key in ('row','lead'):
        # A page-aligned nametable can use a linear 32-word destination.
        # A scrolling viewport must keep the same ring origin on fine X=0.
        replace(s/'nes_planner211.c','if(!backdrop_used && !s->counts[2] && !s->counts[3] && !s->patch_count)\n     memset',
                'if(!(s->raster[first[g]] & (31u<<15)) && !backdrop_used && !s->counts[2] && !s->counts[3] && !s->patch_count)\n     memset')
    if key=='lead':
        # Let the first palette packet finish sooner on warm sprite screens
        # without pending map uploads. Existing pre-arbitrated paths win.
        replace(sink,'*b,unsigned n){\n if(!b||!n||n>4096)', '*b,unsigned n,bool lead){\n if(!b||!n||n>4096)')
        replace(sink,'span(s,4,0,b,544)','span(s,4,0,b,544,false)')
        replace(sink,'span(s,5,0,p->hdma,p->hdma_size)','span(s,5,0,p->hdma,p->hdma_size,false)')
        replace(sink,'span(s,5,offset,raw,prefix)','span(s,5,offset,raw,prefix,false)')
        replace(sink,'span(s,3,0,p->cgram,512)','span(s,3,0,p->cgram,512,!r->map_upload && p->objects>28)')
        replace(sink,'count=run>240?run:count>240?240:count;',
                'count=run>240?run:lead && !at?32:count>240?240:count;')
        replace(s/'main.c',r'          printf("%s ", get_cic_statename(get_cic_state()));','')
    replace(s/'main.c',r'  printf("\n\n" DEVICE_NAME "\nfw " CONFIG_VERSION "\ncpu clock: %d Hz\n", CONFIG_CPU_FREQUENCY);',
            r'  printf("\n" DEVICE_NAME " " CONFIG_VERSION "\n");')
    replace(s/'main.c',r'    printf("%lu B\n", filesize);','')
    replace(s/'main.c',r'    printf("ok\n");','')
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    for k in sys.argv[1:]:
        name,mode=k.split('/')
        assert name in ('packed','prime','mix','stable','plain','scroll','row','lead')
        assert mode in ('debug','release')
        build(name,mode)
