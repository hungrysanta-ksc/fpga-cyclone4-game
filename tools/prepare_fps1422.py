# SPDX-License-Identifier: MIT
"""ARM scheduling experiments on the same 1421 CHR capture and 65816 reader."""
from prepare_fps1421 import ARM as BASE,OUT as LAST,NAME,TREE,RTL,REPO,replace
import shutil,sys
OUT=LAST.parent/'nes-window1422'
ARM=OUT/'tight'

def build(key,mode):
    dst=OUT/key/mode/'link'
    shutil.copytree(BASE/mode/'link',dst)
    s=dst/'src'
    if mode=='debug':
        for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
            f=s/name
            data=f.read_bytes()
            for tag in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                data=data.replace(tag+b'1421',tag+b'1422')
            assert data!=f.read_bytes()
            f.write_bytes(data)
    sink=s/'nes_native_sink165.c'
    from telemetry_fps1422 import apply
    if mode=='debug':apply(s)
    # Prefer the three ordinary OAM packets when a sprite-free transition
    # would otherwise occupy the reader expanding a 400-byte tail.
    if key in ('raw','both','compact','fold','tight'):
        replace(sink,'static bool oam227(struct nes_native_sink165 *s,const uint8_t *b){',
                'static bool oam227(struct nes_native_sink165 *s,const uint8_t *b,unsigned objects){')
        replace(sink,'if(different1393(b+112,b+116,396))','if(!objects || different1393(b+112,b+116,396))')
        replace(sink,'oam227(s,p->oam)','oam227(s,p->oam,p->objects)')
    if key in ('both','pages','wrap','compact','fold','tight'):
        replace(sink,'(p->objects || !r->map_upload || r->map_upload>>32)','(p->objects || !r->map_upload)')
    # Plan an identity row once across a fine-Y wrap. Existing split
    # checks compare the palette epoch and every word of the two rows.
    if key in ('wrap','compact','fold','tight'):
        replace(s/'nes_planner211.c','bool split=fy!=prior_fine+1||',
                '''bool split=(fy!=prior_fine+1 &&
      (prior_fine!=7 || fy || wave || s->counts[3] || s->patch_count || s->counts[2] || backdrop_used))||''')
    if key=='tight':
        # Keep the compressed tail for a full screen of distinct groups.
        replace(sink,'oam227(s,p->oam,p->objects)','oam227(s,p->oam,p->objects || p->groups*8>=224)')
    # Experimental links have a shorter serial banner. The shipped links
    # keep the boot clock and version and omit only the directory UART dump.
    if key in ('fold','tight'):
        replace(s/'main.c',r'''printf("path=%s tgt=%06lx types=", path, tgt_addr);
uart_puts_hex((char*)filetypes);
uart_putc('\n');''','')
        for f in s.glob('nes_*.c'):f.touch()
        return
    replace(s/'main.c','path=%s tgt=%06lx types=', '%s %06lx ')
    replace(s/'main.c',r'\ncpu clock: %d Hz\n',r'\n%d Hz\n')
    if key in ('wrap','compact'):
        replace(s/'main.c',r'  printf("PCONP=%lx\n", LPC_SC->PCONP);','')
        replace(s/'main.c',r'  printf("\n\n" DEVICE_NAME "\nfw " CONFIG_VERSION "\n%d Hz\n", CONFIG_CPU_FREQUENCY);',
               r'  printf("\n" DEVICE_NAME " " CONFIG_VERSION "\n");')
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    for k in sys.argv[1:]:
        name,mode=k.split('/')
        assert name in ('raw','both','pages','wrap','compact','fold','tight')
        assert mode in ('debug','release')
        build(name,mode)
