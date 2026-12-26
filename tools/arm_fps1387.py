# SPDX-License-Identifier: MIT
"""Overlap verified map lookup with the FPGA filling the following D1."""
from prepare_fps1387 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1386',key+b'1387')
                assert d!=f.read_bytes()
                f.write_bytes(d)
            edit(s/'nes_native_runtime165.c',
                 ('unsigned slot=(last1374>>6)==72 ? 8 : (last1374>>6)==74 ? 9 : nes_budget210.bin/2u;',
                  'unsigned slot=(last1374>>7)==43 ? 9 : nes_budget210.bin==6 ? 8 : nes_budget210.bin/2u;'))
        edit(s/'nes_native165.c',
             (' if(s->counts[2]*4>64 && !prepare1287(s,start+count))return fail(s,34);',''),
             (' if((s->state==NES_NATIVE165_RECEIVING && (rx[2]&1)) ||',""" /* D2 and its token confirmation still follow the packet and decoded
  * map CRCs. Intern this immutable prefix while the next block fills.
  * The final directory and OBJ checks precede D3 as before. */
 if(!s->next_kind && !s->wide &&
    !prepare1287(s,s->at[0]))return fail(s,34);
 if((s->state==NES_NATIVE165_RECEIVING && (rx[2]&1)) ||"""))
        if root.name!='arm02':
            # The lookup touches private receiver scratch only. D0 must
            # still confirm D2 before the client can see anything.
            f=s/'nes_native165.c'
            t=f.read_text()
            i=t.index(' /* D2 replies before retirement.')
            j=t.index(' /* D2 and its token confirmation',i)
            k=t.index(' if((s->state==NES_NATIVE165_RECEIVING && (rx[2]&1))',j)
            t=t[:i]+""" /* Overlap the verified prefix with production of the next
  * block. No publication or subsequent D1 before the checked D0.
  * A failed lookup aborts the entire stream. */
 if(!s->next_kind && !s->wide && !prepare1287(s,s->at[0]))return fail(s,34);
"""+t[i:j]+t[k:]
            f.write_bytes(t.encode())
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
