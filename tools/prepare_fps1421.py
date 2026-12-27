# SPDX-License-Identifier: MIT
"""ARM scheduling experiments on the same 1420 CHR capture and 65816 reader."""
from prepare_fps1420 import ARM as BASE,OUT as LAST,NAME,TREE,RTL,REPO,replace
import shutil,sys
OUT=LAST.parent/'nes-window1421'
ARM=OUT/'steady'

def build(key,mode):
    dst=OUT/key/mode/'link'
    shutil.copytree(BASE/mode/'link',dst)
    s=dst/'src'
    if mode=='debug':
        for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
            f=s/name
            data=f.read_bytes()
            for tag in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                data=data.replace(tag+b'1420',tag+b'1421')
            assert data!=f.read_bytes()
            f.write_bytes(data)
    sink=s/'nes_native_sink165.c'
    rt=s/'nes_native_runtime165.c'
    # Reuse is optional. On a left-only map update with no OBJ, ordinary
    # CGRAM and compressed OAM finish sooner than the 65816 tail comparison.
    # Keep both acknowledged identities, coverage checks and cold-bank rules.
    if key in ('ordinary','cuts','steady'):
        replace(sink,'bool reuse=same&&p->objects<=112/4', 'bool reuse=same&&(p->objects || !r->map_upload || r->map_upload>>32)&&p->objects<=112/4')
    if key=='fence':
        replace(sink,'op==3?NES_FINAL553:', '(op==3 || op==9)?NES_FINAL553:')
    if key in ('cuts','steady'):
        replace(rt, """if(reason<=1 && progress && (r->state==NES_NATIVE165_COMMITTED ||
    r->state==NES_NATIVE165_IDLE) &&""", """/* Keep receiving the next frame on checked credits, one block at
  * a time. Only COMMITTED can renew the seven-block allowance. */
 if(reason<=1 && progress &&""")
        replace(rt,'static bool wait634(', 'static __attribute__((optimize("Oz"))) bool wait634(')
        # Runtime init binds the resident before the first transfer. A loan
        # must never read through an unprepared resident, even on a cold start.
        replace(rt,'s->resident && s->resident->open && !s->resident->prepared','!s->resident->prepared')
        replace(rt,'s->resident && s->resident->prepared)reason=4;', 's->resident->prepared)reason=4;')
        wide='(s->plan.bank_history==1 || nes_board_id==0xa7 || NES_MX195(nes_board_id))'
        text=rt.read_text()
        assert text.count(wide)==2
        text=text.replace(wide,'wide').replace(' bool retry1308=', ' bool wide='+wide+';\n bool retry1308=')
        rt.write_bytes(text.encode())
    if key in ('cuts','steady') and mode=='debug':
        replace(rt,'[57.50,58) and [58,58.60)', '[10.50,11.50) and [38,39)')
        replace(rt,'10+(last1374>=5800)', '10+(last1374>=3800)')
        replace(rt,'slot<10 || last1374-5750u<110',
                'slot<10 || last1374-1050u<100 || last1374-3800u<100')
    if key=='steady':
        # Keep OBJ timing intact. More input can delay the next ordinary
        # packet even on a returned credit, especially near VBlank.
        replace(rt,'if(reason<=1 && progress &&\n    s->transport.last[1]>=3',
               'if(reason<=1 && progress && (!s->video->objects || r->state!=NES_NATIVE165_RECEIVING) &&\n    s->transport.last[1]>=3')
        # Trim the UART banner. Keep clock, version and device name.
        replace(s/'main.c',r'\n===============\nfw ver.: ',r'\nfw ')
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    for k in sys.argv[1:]:
        name,mode=k.split('/')
        assert name in ('ordinary','fence','cuts','steady')
        assert mode in ('debug','release')
        build(name,mode)
