# SPDX-License-Identifier: MIT
"""Debug-only ACK peak partition. Keep planner and input policy at 1382."""
from prepare_fps1385 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        if mode=='release':continue
        s=link/'src'
        for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
            f=s/name
            d=f.read_bytes()
            for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                d=d.replace(key+b'1382',key+b'1385')
            assert d!=f.read_bytes()
            f.write_bytes(d)
        edit(s/'nes_native_runtime165.c',
             ('uint32_t *peak=ptrcache+1760+8*nes_budget210.bin;', '''/* Keep all ACKs in the history. The two narrow peak slots
    * use completion time only. Regular maxima merge by ten seconds. */
   unsigned slot=(last1374>>6)==72 ? 8 : (last1374>>6)==74 ? 9 : nes_budget210.bin/2u;
   uint32_t *peak=ptrcache+1760+8*slot;'''),
             ('ptrcache+1866+3*nes_budget210.bin','ptrcache+1866+3*slot'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
