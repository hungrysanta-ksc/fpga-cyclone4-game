# SPDX-License-Identifier: MIT
from board_fps1471 import OUT as BASE
from nes_library1458 import save
from unittest.mock import patch
import sys,rtl_fps1470 as r
OUT=BASE.parent/'nes-window1472'
N=10

if __name__=='__main__':
    with patch.multiple(r,OUT=OUT,N=N,slot=lambda:save(r.CRC,2,3).read_bytes()[36:]):
        if 'boat' in sys.argv:r.capture()
        if 'idle' in sys.argv:
            for i in range(N):r.check('idle'+str(i),'idle'+str(i))

    if set(sys.argv[1:]) & {'water','moving'}:
        from test_cart1148 import scene
        state=scene('tmnt700',OUT=OUT/'water',CARTS=r.CARTS,GAMES={'tmnt':('vrc4d',r.CRC)})
        with patch.multiple(r,OUT=OUT/'motion',N=4,slot=lambda:state):
            if 'water' in sys.argv:r.capture()
            if 'moving' in sys.argv:
                for i in range(4):r.check(f'idle{i}',f'idle{i}')
    for arg in sys.argv[1:]:
        if arg=='fire':
            from shutil import copytree
            from pad_fps1472 import source
            def simulate(name,b,top,tb,files,**kw):
                tb=tb.replace('%d %h %h %h %h','%d %b %h %h %h')
                kw['pins']=BASE/frame/'prior/fire14-pins.txt'
                return runbench(name,b,top,tb,files,**kw)
            def validate(name):
                fields=r.fields(name,OUT=OUT,edition=1338)
                print(name,list(map(len,fields)),flush=True)
            runbench=r.prior.run
            for frame in ('2220','450'):
                key='fire'+frame
                copytree(source('sh2u'),OUT/key/'board',dirs_exist_ok=True)
                with patch.multiple(r.prior,OUT=OUT,run=simulate,compare=validate),patch.object(r.prior.flash,'test',lambda k:None):
                    r.prior.check(key)
        if arg in ('loadbnd','loadgim'):
            import loader_fps1470 as ld
            from loader_cart1102 import run
            k=arg[4:]
            def loader(n,board,top,tb,files,**kw):
                if k=='bnd':
                    tb=tb.replace('clk,rst,mode[0],action','clk,rst,mode[0],mode[1],action')
                return run('loader-'+k,board,top,tb,files,OUT=OUT,timeout=400)
            class Folder:
                def __truediv__(self,name):
                    return OUT/(k+'/fit/inputs' if name=='v47' else name)
            with patch.multiple(ld,OUT=Folder(),run=loader):ld.test('v47',k+'/fit3')
        if arg in ('spi','spigim'):
            k='gim' if arg=='spigim' else 'f7u'
            import check_boot1470 as boot
            from loader_cart1102 import run
            class Sources:
                def __truediv__(self,name):
                    return OUT/str(name).replace('fit-epoch/inputs','active/'+k)
            def compare(name,tree,top,tb,modules,**kw):
                tb=tb.replace('[20:0] tag','[19:0] tag').replace('[20:0] aa','[19:0] aa')
                tb=tb.replace("21'h140000,","20'h60000,,").replace("21'hfffff","20'h3ffff").replace("21'h100000","20'h40000").replace("21'h13ffff","20'h5ffff")
                tb=tb.replace('for(integer j=7;j>=2;j--)crc=orig.crc_byte(crc,data[8*j+:8]);',
                    "for(integer j=63;j>=16;j--)crc={crc[6:0],1'b0}^((crc[7]^data[j])?8'h07:8'h00);")
                return run('boot-'+k,OUT/'compact'/k,top,tb,modules,OUT=OUT)
            with patch.multiple(boot,run=compare,OUT=Sources()):boot.test()
        if '-' in arg:
            from supply_fps1472 import supply
            supply(*arg.split('-'))
