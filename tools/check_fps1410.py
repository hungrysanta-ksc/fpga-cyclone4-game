# SPDX-License-Identifier: MIT
from play_fps1410 import OUT,BASE,slot,sys,json,crc32
from check_fps1408 import GAMES,check,rom
from check_cart_state1059 import state
from saves_fps1408 import saves
from report_fps1408 import SCENES
from routes_fps1408 import verify
from concurrent.futures import ProcessPoolExecutor
from package_boards1311 import image
ARM=OUT/'arm01'
TARGETS=('m5j','b153')
def trial(tree):
    return (OUT if tree in TARGETS else BASE)/(tree+'01')

def single(k):
    check(ARM,k,trace=True)
    for mode in ('debug','release'):
        f=k+'-'+mode+'.spi'
        assert (ARM/f).read_bytes()==(BASE/'arm01'/f).read_bytes()
def save(k):
    if k in ('jp','jk','jump'):
        for key in {'jp':['jpa'],'jk':['jkb','jka'],'jump':['jumpa']}[k]:
            payload=slot(key)
            chip=GAMES[k][0]
            raw=rom(k).read_bytes()
            for mode in ('debug','release'):
                assert state(chip,crc32(raw),len(raw)-16,len(payload),BASE/'arm01',256 if k=='jump' else 8192,mode,
                       has_battery=True,header_battery=True,gameplay=payload,restore_root=ARM,check_lengths=True)==payload
                print('PASS existing',mode,key,len(payload),flush=True)
    else:
        path=BASE/'live-fk02/chaos3520-gameplay.bin' if k=='chaos' else BASE.parent/'nes-window1408'/(SCENES[k][0]+'-gameplay.bin')
        saves(ARM,k,path.read_bytes())

if __name__=='__main__':
    if sys.argv[1]=='routes':
        results={m:verify(ARM,m) for m in ('debug','release')}
        (OUT/'routes.json').write_text(json.dumps(results,indent=2))
        assert results==json.loads((BASE/'routes.json').read_bytes())
    elif sys.argv[1]=='menu':
        from check_cart1102 import menu
        from shutil import copyfile
        root=OUT/'menu'
        for name in (*TARGETS,'m5a'):
            (root/name).mkdir(exist_ok=True,parents=True)
            copyfile(trial(name)/name/'sink-program.hex',root/name/'sink-program.hex')
        for group,settle in [(TARGETS,True),(('m5a',),False)]:
            menu(root,group,settle=settle,client_root=OUT.parent)
            for kind in ('resume','load','exit','turbo'):
                copyfile(root/f'menu-{kind}.log',root/f'{group[0]}-{kind}.log')
            print('PASS menu',*group,flush=True)
    elif sys.argv[1]=='images':
        for name in TARGETS:
            r=image(ARM,trial(name),tree=name,filename=f'nes-{name}.bi3',chr_sram=True)
            print(name,r['image_bytes'],r['min_slack_ns'],flush=True)
    else:
        with ProcessPoolExecutor(2) as pool:
            list(pool.map(single if sys.argv[1]=='arm' else save,sys.argv[2:] or ('jp','jk','adv','jump','chaos')))
