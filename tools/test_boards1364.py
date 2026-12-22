# SPDX-License-Identifier: MIT
"""Replay the same 12 NMI pairs against one physical configuration."""
import sys,traceback,shutil
from unittest.mock import patch
from prepare_boards1364 import OUT,TREE
import test_boards1343 as cd
import test_boards1329 as mm
import test_boards1330 as cold
import loader_cart1102 as spi
from test_boards1311 import change

def boot(root,key):
    serial=key in mm.CARTS
    small=key=='ser32'
    base=spi.run
    def run(name,b,top,tb,*a,**kw):
        tb=change(tb,"rx[1]!=='hd1","rx[1]!=='hdf")
        tb=change(tb,"packet('h60,0,'h42)","packet('h60,0,'h52)")
        if serial:
            tb=change(tb,"packet('h60,0,130);packet('h60,0,106);",
                      f"packet('h60,0,{70 if small else 66});packet('h60,0,130);")
            tb=change(tb,"packet('h60,0,130+fast)",f"packet('h60,0,{70 if small else 66}+fast)")
            if small:
                tb=change(tb,'N=262144','N=163840')
                tb=change(tb,'N==163840 ? 131072','N==163840 ? 32768')
        base(name,b,top,tb,*a,**kw)
    with patch.object(spi,'run',run),patch.object(cd,'CARTS',{**cd.CARTS,**mm.CARTS}):
        cd.boot(root,key,prg128=serial)

def boundary(root):
    base=spi.run
    def run(name,b,top,tb,*a,**kw):
        for old,new in [('m<26','m<28'),('id=m==25',"id=m==27?'hae:m==26?'h94:m==25"),
                        ('n=m==25',"n=m==27?'h28000:m==26?'h40000:m==25"),
                        ('arg=m==25','arg=m==27?71:m==26?67:m==25'),('cd_small!==(m==24)','cd_small!==(m==24 || m>=26)'),
                        ("address=m==24?", "address=m==24 || m>=26?"),
                        ('wide_chr(nr_config[4:3]==2)','wide_chr(nr_config[4:3]==2 && (!cd_small || nr_config[1]))')]:
            tb=change(tb,old,new)
        base(name,b,top,tb.replace('104 ','112 '),*a,**kw)
    with patch.object(spi,'run',run):cd.boundary(root)

def serial(root,key):
    base=spi.run
    def run(name,b,top,tb,*a,**kw):
        if top=='cart1104_tb':
            small="small_mode" if name=='partial' else str(int("chr_mask(20'h7fff)" in tb))
            tb=change(tb,'cart_top dut(',f"cart_top dut(.flags({small} ? 64'hc8000 : 64'hc0000),")
        return base(name,b,top,tb,*a,**kw)
    def play(*args,**kwargs):
        adapt=kwargs['adapt']
        def wire(tb):
            tb=adapt(tb)
            for n in (0,1):
                cfg=f".s1_small(1'b{n}),"
                tb=tb.replace('nes_probe core('+cfg,f"nes_probe core(.cd_small(1'b1),.nr_config(5'd{16+2*n}),")
                tb=tb.replace('nes_rom_early service('+cfg,f"nes_rom_early service(.cd(1'b1),.wide_chr(1'b{n}),")
            assert 's1_small' not in tb
            return tb
        kwargs['adapt']=wire
        return original(*args,**kwargs)
    original=mm.run
    with patch.object(spi,'run',run),patch.object(mm,'run',play),patch.object(cold,'run',play):
        if key=='serial':
            mm.guards(root,registers_only=True)
            mm.partial(root)
        elif key=='streams':
            for game in mm.GAMES:mm.stream(root,game)
        elif key=='cold':
            for game in mm.GAMES:cold.cold(root,game)
        else:mm.play(root,key)


def guards(root):
    import test_boards1363 as sweep
    import json
    from prepare_boards1364 import CDX,S1
    def folder(key,mode='debug'):
        return {'cs1':root/'fit','cdx':CDX.parent/'fit','s1u':S1.parent/'fit'}[key]
    with patch.multiple(sweep,NAMES=['cdx','s1u',TREE],folder=folder,OUT=root):
        sweep.simulate(include_release=False)
    args={k:set(v['arguments']) for k,v in json.loads((root/'begin.json').read_bytes()).items()}
    assert not args['cdx']&args['s1u'] and args[TREE]==args['cdx']|args['s1u'] and len(args[TREE])==56
    base=spi.run
    def run(name,b,top,tb,*a,**kw):
        if name=='readback':
            tb=change(tb,'m<8','m<10')
            tb=change(tb,'cd=m==6;short_prg=m<6 && m[0];mask=m==7',
                      'cd=m==6 || m>=8;short_prg=m==9 || (m<6 && m[0]);mask=m>=7')
            tb=change(tb,'total=prg+','total=m==9 ? 163840 : prg+')
            tb=change(tb,'readback 8 sizes','readback 10 modes')
        elif name=='full-load':
            tb=change(tb,".cd(1'b0),.short_prg(1'b0)",".cd(1'b1),.short_prg(1'b1)")
            tb=tb.replace('32768','131072')
            name='full-load-ser32'
        return base(name,b,top,tb,*a,**kw)
    with patch.object(spi,'run',run):
        cd.readback(root)
        cd.full_load(root)

def retain(root):
    """Keep the NMI logs separate from MMC1's reset raster of the same name."""
    keep=root/'gameplay'
    keep.mkdir(exist_ok=True)
    for key in [*cd.SCENES,*mm.SCENES,'title']:
        edition=1343 if key in cd.SCENES else 1329
        for f in (f'{key}-vsim.log',f'{key}-pins.txt',f'replay-{edition}-{key}-vsim.log'):
            if not (keep/f).exists():shutil.copyfile(root/f,keep/f)

def tests(root,key):
    if key=='boot':
        for k in [*cd.CARTS,*mm.CARTS]:boot(root,k)
    elif key=='boundary':boundary(root)
    elif key=='guards':guards(root)
    elif key=='regs':cd.registers(root)
    elif key=='streams':
        for k in cd.GAMES:cd.stream(root,k)
        serial(root,key)
    elif key=='cold':
        retain(root)
        for k in cd.GAMES:cd.play(root,k,True)
        serial(root,key)
    elif key in cd.GAMES:
        cd.play(root,key)
        cd.checkpoint(root,key)
        assert (root/(key+'-gameplay.bin')).read_bytes()==(cd.OUT/'trial01'/(key+'-gameplay.bin')).read_bytes()
    else:serial(root,key)

if __name__=='__main__':
    root=OUT/sys.argv[1]
    failed=[]
    with patch.object(cd,'TREE',TREE),patch.object(mm,'TREE',TREE),patch.object(cold,'TREE',TREE):
        for key in sys.argv[2:] or ['boot','boundary','regs','serial','streams',*cd.GAMES,*mm.SCENES,'title','cold','guards']:
            print('RUN',key,flush=True)
            try:tests(root,key)
            except Exception:
                traceback.print_exc()
                failed.append(key)
            else:print('OK',key,flush=True)
    if failed:raise SystemExit(str(failed))
