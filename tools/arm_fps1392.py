# SPDX-License-Identifier: MIT
"""Bounded input and receipt polling for the shared ARM path."""
from prepare_fps1392 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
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
                    d=d.replace(key+b'1391',key+b'1392')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        runtime=s/'nes_native_runtime165.c'
        if root.name!='quiet':
            # The tail after the first 17 blocks may borrow at most
            # two complete input blocks before checking E0 again.
            edit(runtime,('s->prefetch_left<=23 ||','(s->prefetch_left<=23 && (s->prefetch_left&1)) ||'),
                 ('one per E0','up to two per E0'),
                 ('<84u*40u','<84u*16u'))
        if root.name!='rx':
            us={'arm02':80,'arm03':112}.get(root.name,96)
            edit(runtime,('pause(ctx,check,reason,false,84u*64u);',
                          f'pause(ctx,check,reason,false,84u*{us}u);'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
