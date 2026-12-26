# SPDX-License-Identifier: MIT
"""Decode partial CHR receipts for both target banks."""
from prepare_fps1388 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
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
                    d=d.replace(key+b'1387',key+b'1388')
                assert d!=f.read_bytes()
                f.write_bytes(d)
            # Retain all UART values and complete SD records in the limited debug image.
            for name,pairs in [('main.c',[('cmd was %x, going to snes main loop','loop %x'),('snes loop cmd=%02x','cmd=%02x')]),
                               ('snes.c',[('snes_bootprint: illegal line %d (range: 0..%d)','boot line %d (0..%d)'),('snes_bootprint, line %d:', 'boot %d:')])]:
                f=s/name
                d=f.read_bytes()
                for a,b in pairs:
                    assert d.count(a.encode())==1
                    d=d.replace(a.encode(),b.encode())
                f.write_bytes(d)
        edit(s/'nes_native165.c',
             ('(version && (flags&385))','(version && !(flags&1) && (flags&384))'),
             ('version ? 256+(flags>>1)', 'version ? ((flags&1)?((flags==511?0:767^(flags>>1))):256+(flags>>1))'))
        edit(s/'nes_resident211.c',
             ('if(changed>=256 ?', '''/* 2235 mixed-mode mask repeats each 4KiB of physical CHR.
  * Keep the full-page and single-group legacy encodings. */
 if(changed&256 ?'''), ('((key>>6)&7u)', '((key>>(6-(changed>>9)))&7u)'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
