# SPDX-License-Identifier: MIT
"""Run sequentially under the existing licensed Starter wrapper."""
import sys,traceback,shutil
from play_cart1424 import OUT,rom
from arm_cart1424 import GAMES
from test_cart1102 import seed,run

def replay(case):
    if case=='cs1-spi':
        from spi_fps1414 import run as check_spi
        return check_spi('primary', family='cs1', base=OUT/'bubble')
    if case in ('mn-boot','mn-sweep'):
        import mnboot_cart1424 as mn
        return getattr(mn,case[3:])()
    if case=='bubble':
        from bubble_cart1424 import gameplay
        return gameplay()
    if case in ('jh-irq','jh-boot'):
        from jhtest_cart1424 import unit,boot
        return (unit if case=='jh-irq' else boot)()
    if case.startswith(('cv-','sala:','dizzy:')):
        from cvtest_cart1424 import replay as cv
        return cv(case)
    if case.startswith('metroid:'):
        from cvmetroid_cart1424 import replay as mmc1
        return mmc1(case)
    game,stamp,folder=case.split(':')
    root=OUT/folder
    root.mkdir(exist_ok=True)
    key=game+stamp
    chip,name,words=GAMES[game]
    cap=OUT/'ref'/key
    board={'mn4':OUT/'mn04','jh':OUT/'jh01','m36':OUT.parent/'nes-window1361/trial01'}[name]/name
    if not (root/name).exists():shutil.copytree(board,root/name)
    (root/(key+'.trace')).write_bytes((cap/'state').read_bytes()[:-1024]+b'\x89PNG')
    p=c=17
    if name=='jh':
        from jhtest_cart1424 import setup
        key,state,adapt=setup(game,key,root,cap)
    else:
        state=seed(key,OUT=root)
        state[20]&=~8
        if name=='mn4':
            def adapt(tb):
                return tb.replace('nes_probe core(',"nes_probe core(.nrom(1'b0),.m4_small(1'b1),.mt_small(1'b1),.vertical(1'b0),").replace(
                    'nes_rom_early service(',"nes_rom_early service(.nrom(1'b0),.m4_small(1'b1),")
        else:
            p,c=19,18
            def adapt(tb):
                cfg=".wide(1'b1),.tv_small(1'b0),.tv_horizontal(1'b0),"
                for start in ('nes_probe core(','nes_rom_early service('):
                    assert tb.count(start)==1
                    tb=tb.replace(start,start+cfg)
                return tb
    assert len(state)==words*8
    run(key,OUT=root,GAMES={key:(name,0)},CARTS={name:(chip,p,c,1)},
        seed=lambda _:state,rom=lambda _:rom(game),adapt=adapt,record_trace=True,buttons=0)

if __name__=='__main__':
    failures=[]
    for case in sys.argv[1:]:
        print('BEGIN',case,flush=True)
        try:
            replay(case)
            print('PASS',case,flush=True)
        except Exception:
            traceback.print_exc()
            failures.append(case)
    if failures:raise SystemExit(str(failures))
