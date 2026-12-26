# SPDX-License-Identifier: MIT
"""Service ready input blocks together within existing SPI and retirement bounds."""
from prepare_fps1379 import OUT as LAST,edit,shutil,sys,NAME,TREE,REPO
OUT=LAST.parent/'nes-window1380'
BASE=LAST/'arm01'
RTL=LAST/'fit05'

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
                    d=d.replace(key+b'1379',key+b'1380')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        f=s/'nes_native_runtime165.c'
        group='(s->prefetch_left<=23 && (s->prefetch_left&3)==3)'
        if root.name in ('one','literal','fit','direct','copy','packed','palette'):
            edit(f,(group,'s->prefetch_left<=23'),('up to four per E0','one per E0'))
            if root.name in ('literal','direct','copy','packed','palette'):
                # MVN from the packet window instead of the slow word fill loop.
                edit(s/'nes_native_sink165.c',
                     ('section!=2 || s->serial>2 || nes_board_id==0xa7',
                      'section==5 || nes_board_id==0xa7 || !data' if root.name in ('copy','packed','palette') else 'section!=2 || nes_board_id==0xa7'))
            if root.name=='palette':
                edit(s/'nes_native_sink165.c',('32,96,232,152','240,240,32'))
            if root.name in ('literal','fit','packed'):
                # 4-byte runs include only low attributes. Always send all
                # 32 bytes of packed high attributes separately.
                p=s/'nes_native_sink165.c'
                prefix=240
                edit(p,(' if(memcmp(b+112,b+116,396))',f''' unsigned n=112;
 if(memcmp(b+112,b+116,396))n={prefix};
 if(n!=112 && memcmp(b+n,b+n+4,508-n))'''),
                     ('b,112)&&packet_wire(s,8,4,112,b+112,4,400)','b,n)&&packet_wire(s,8,4,n,b+n,4,512-n)'))
        elif root.name in ('single','batch','burst'):
            cadence={'single':'true','batch':'!(s->prefetch_left&3)','burst':'false'}[root.name]
            begin=f.read_text().index('   /* At the original 17-block cutoff')
            end=f.read_text().index('   if(!check(ctx))return false;',begin)
            src=f.read_text()
            f.write_text(src[:begin]+'''   /* Recheck the sealed receipt at a complete D2 boundary only.
    * Leave ordinary input and the NROM startup cadence alone. */
   if(reason!=2 || (NES_MX195(nes_board_id) && '''+cadence+''') ||
      (nes_board_id==0xa7 && ((s->prefetch_left<=23 && (s->prefetch_left&3)==3) ||
       (s->frames<2 && (s->prefetch_left&3)==1))))break;
'''+src[end:])
        elif root.name!='four':
            raise ValueError(root.name)
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
