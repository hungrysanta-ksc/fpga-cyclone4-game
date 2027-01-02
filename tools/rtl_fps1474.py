# SPDX-License-Identifier: MIT
"""Use the same real PPU pins for both collectors, including primary OAM identity."""
from board_fps1474 import inherited,OUT,BASE
from test_cart1148 import scene
from rtl_fps1470 import run,config,change,CARTS,CRC,rom,fields
from loader_cart1102 import run as simulate,TESTS
from shutil import copytree
import json,sys,re

RTL=OUT/'active/v47'
MODULES='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'

def capture(key,idx,num,buttons):
    src=BASE.parent/'nes-window1472/water' if key.startswith('idle') else OUT/'play'
    if key.startswith('jump'):src=OUT/'play/jump'
    state=scene('tmnt'+str(idx),OUT=src,CARTS=CARTS,GAMES={'tmnt':('vrc4d',CRC)})
    def adapt(tb):
        tb=config(tb,'vrc4d')
        tb=change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','')
        tb=change(tb,'integer pins_fd,', 'integer screens=0; integer pins_fd,')
        tb=change(tb,'recording=0;complete=1;$fclose(pins_fd);',
                    f'recording=0;screens++;delayed_ce=0;if(screens=={num})begin complete=1;$fclose(pins_fd);end')
        tb=change(tb,'delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
        tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
        return change(tb,'5200000','18000000')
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
    rows=[]
    tb=(TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=change(tb,'logic [7:0] obj_attribute,obj_x','logic [10:0] obj_attribute;logic [7:0] obj_x')
    tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    for i in range(num):
        pair={}
        for old,b in ((True,inherited('v47')),(False,RTL)):
            name=('old' if old else 'idle')+str(i)
            code=tb if not old else change(tb,'.obj_attribute(obj_attribute)',".obj_attribute(obj_attribute[7:0]&8'he3)")
            log=simulate('replay-1338-'+name,b,'replay1106',code,MODULES,OUT=out,pins=out/f'idle{i}-pins.txt')
            capture=next(l for l in log.splitlines() if 'CAPTURE pins=' in l)
            print(key,name,capture,flush=True)
            info=pair['old' if old else 'new']=dict(re.findall(r'(\w+)=(\w+)',capture))
            assert info['owned']=='1'
            if info['valid']=='1':
                p=fields(name,OUT=out,edition=1338)
                assert len(p[1])==len(p[4])==224 and len(p[2])==int(info['objects'])
                if old:base=p
                elif pair['old']['valid']=='1':
                    assert p[:2]==base[:2] and p[3:]==base[3:]
        rows.append(pair)
    (out/'compare.json').write_text(json.dumps(rows,indent=2))


if __name__=='__main__':
    for arg in sys.argv[1:]:
        if arg=='compact':
            root=OUT/'hold/v47'
            ref=(RTL/'nes_capture_lease201.sv').read_text()
            src=ref.replace('module nes_capture_lease201(', 'module reference1473(')
            log=simulate('lease',root,'tb_lease1473',src+(TESTS.parents[1]/'tools/lease_fps1473.sv').read_text(),
                         'nes_capture_lease201',OUT=OUT)
            print(next(line for line in log.splitlines() if 'PASS lease' in line))
            names=['nes_run_observer134','nes_screen_status151']
            src=''.join((RTL/(n+'.sv')).read_text().replace('module '+n+'(', 'module '+n+'_ref(')+'\n' for n in names)
            tb=(TESTS.parents[1]/'tools/shift_fps1473.sv').read_text()
            log=simulate('shift',root,'tb_shift1473',src+tb,
                         ' '.join(names+['nes_menu_reply','nes_display1010','nes_ppu_history157']),OUT=OUT)
            print(next(line for line in log.splitlines() if 'PASS snapshot' in line))
        elif arg in ('history','reference'):
            import history_fps1474
            history_fps1474.check('hold' if arg=='history' else 'active')
        elif arg.startswith('check-'):
            _,key,n=arg.split('-')
            replay(key,int(n))
        else:
            key,idx,n,buttons=arg.split('-')
            capture(key,int(idx),int(n),int(buttons))
            replay(key,int(n))
