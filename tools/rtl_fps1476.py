# SPDX-License-Identifier: MIT
"""Use the same real PPU pins for both versions of the planner."""
from board_fps1475 import OUT as BASE
from nes_library1458 import save, header
OUT=BASE.parent/'nes-window1476'
from rtl_fps1470 import run,config,change,CARTS,CRC,rom,fields
from loader_cart1102 import run as simulate,TESTS
from shutil import copytree
import json,sys,re

RTL=BASE/'active/v47'
MODULES='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'

def capture(key,idx,num,buttons):
    path=save(CRC,idx,1)
    assert header(path)==(CRC,0x80000,idx,1)
    state=path.read_bytes()[36:]
    def adapt(tb):
        tb=config(tb,'vrc4d')
        tb=change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','')
        tb=change(tb,'integer pins_fd,', 'integer screens=0; integer pins_fd,')
        tb=change(tb,'recording=0;complete=1;$fclose(pins_fd);',
                    f'recording=0;screens++;delayed_ce=0;if(screens=={num})begin complete=1;$fclose(pins_fd);end')
        tb=change(tb,'delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
        tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
        return change(tb,'5200000','65000000')
    out=OUT/key
    copytree(RTL,out/'v47',dirs_exist_ok=True)
    run('slot',OUT=out,GAMES={'slot':('v47',CRC)},CARTS={'v47':CARTS['vrc4d']},
        seed=lambda _:state,rom=lambda _:rom(CRC),buttons=buttons,record_trace=True,pins_only=True,adapt=adapt)
    with (out/'slot-pins.txt').open('rb') as inp:
        for i in range(num):
            with (out/f'idle{i}-pins.txt').open('wb') as dst:
                for line in inp:
                    dst.write(line)
                    if int(line.split()[2],16)==234:break
        assert not inp.read()



def replay(key,num):
    out=OUT/key
    out.mkdir(exist_ok=True)
    rows=[]
    tb=(TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=change(tb,'logic [7:0] obj_attribute,obj_x','logic [10:0] obj_attribute;logic [7:0] obj_x')
    tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    for i in range(num):
        name='idle'+str(i)
        log=simulate('replay-1338-'+name,RTL,'replay1106',tb,MODULES,OUT=out,pins=out/f'idle{i}-pins.txt')
        capture=next(l for l in log.splitlines() if 'CAPTURE pins=' in l)
        print(key,name,capture,flush=True)
        info=dict(re.findall(r'(\w+)=(\w+)',capture))
        assert info['owned']=='1'
        if info['valid']=='1':
            p=fields(name,OUT=out,edition=1338)
            assert len(p[1])==len(p[4])==224 and len(p[2])==int(info['objects'])
        rows.append(info)
    (out/'compare.json').write_text(json.dumps(rows,indent=2))



if __name__=='__main__':
    for a in sys.argv[1:]:
        if a.startswith('check-'):
            _,key,n=a.split('-')
            replay(key,int(n))
        else:
            key,idx,n,buttons=a.split('-')
            capture(key,int(idx),int(n),int(buttons))
