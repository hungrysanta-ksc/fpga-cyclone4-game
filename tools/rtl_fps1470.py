# SPDX-License-Identifier: MIT
"""Restore the actual checkpoint on V47. Keep consecutive settled PPU inputs."""
from play_fps1470 import OUT, CRC, slot, rom
from shutil import copytree
from test_boards1362 import run, config, CARTS, change
from plan_cart1106 import fields
from unittest.mock import patch
import rtl_cart1467 as prior
import sys, json, traceback

REVIEW = OUT.parent/'nes-window1468'
N = 12
KEYS = [k for k,v in json.loads((REVIEW/'review.json').read_bytes()).items()
        if v['source']=='full' and k not in ('mxr','v26')]


def capture():
    copytree(REVIEW/'v47/board',OUT/'v47',dirs_exist_ok=True)
    def adapt(tb):
        tb = config(tb,'vrc4d')
        tb = change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','')
        tb = change(tb,'integer pins_fd,', 'integer screens=0; integer pins_fd,')
        tb = change(tb,'recording=0;complete=1;$fclose(pins_fd);',
                    f'recording=0;screens++;delayed_ce=0;if(screens=={N})begin complete=1;$fclose(pins_fd);end')
        tb = change(tb,'delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
        return change(tb,'5200000','15000000')
    run('slot',OUT=OUT,GAMES={'slot':('v47',CRC)},CARTS={'v47':CARTS['vrc4d']},
        seed=lambda _:slot(),rom=lambda _:rom(CRC),buttons=0,record_trace=True,pins_only=True,adapt=adapt)
    with (OUT/'slot-pins.txt').open('rb') as inp:
        for i in range(N):
            with (OUT/f'idle{i}-pins.txt').open('wb') as dst:
                for line in inp:
                    dst.write(line)
                    if int(line.split()[2],16)==234:break
        assert not inp.read()


def check(k, pin=None):
    simulate=prior.run
    def replay(n,b,top,tb,files,**kw):
        if pin is not None:
            b=OUT/'v47'
            kw['pins']=OUT/f'{pin}-pins.txt'
        tx=(b/'nes_native_frame201.sv').read_text()
        if 'input wire [10:0] obj_attribute' in tx:
            # The fixture has no primary OAM addresses. Give each fetch
            # position a distinct synthetic owner in scanline priority order.
            tb=change(tb,' nes_native_frame201 #',' wire [2:0] rank1470=(dot-257)>>3;\n nes_native_frame201 #')
            tb=change(tb,'.obj_attribute(obj_attribute)',".obj_attribute({rank1470,obj_attribute[7:5],3'b000,obj_attribute[1:0]})")
        if 'm4_small' in tx:
            tb=change(tb,' dut('," dut(.m4_small(1'b0),.vertical(1'b0),")
        if 'mz_ext' in tx:
            tb=change(tb,' dut('," dut(.mz_ext(1'b0),")
        return simulate(n,b,top,tb,files,**kw)
    def validate(name):
        p=fields(name,OUT=OUT,edition=1338)
        assert len(p[1])==len(p[4])==224
        print(name,list(map(len,p)),flush=True)
    with patch.multiple(prior,OUT=OUT,run=replay,compare=validate),patch.object(prior.flash,'test',lambda k:None):
        copytree(REVIEW/(k if pin is None else 'v47')/'board',OUT/k/'board',dirs_exist_ok=True)
        prior.check(k)


if __name__=='__main__':
    if 'capture' in sys.argv:capture()
    if 'idle' in sys.argv:
        for i in range(N):check(f'idle{i}',f'idle{i}')
    if 'expand' in sys.argv:
        failed=[]
        for k in KEYS:
            try:check(k)
            except Exception:
                failed.append(k)
                traceback.print_exc()
        assert not failed,failed
    if 'stress' in sys.argv:
        import supply_fps1470 as supply
        supply.verify()
    if 'adapted' in sys.argv:
        for k in KEYS:
            text=(REVIEW/k/'board/nes_native_frame201.sv').read_text()
            if 'input wire [10:0] obj_attribute' in text or 'mz_ext' in text:check(k)
    if 'loaders' in sys.argv:
        import loader_fps1470 as loader
        loader.test('v47','fit-carry')
        loader.test('cs1','fit-cs1')
    if 'axd' in sys.argv:
        import loader_fps1470 as loader
        loader.test('axd','fit-axd')
    if 'buses' in sys.argv:
        import check_bus1470 as bus
        for k in ('fk','vrc6'):bus.test(k)
    if 'epoch' in sys.argv:
        import check_control1470 as ctl
        ctl.epoch()
    if 'select' in sys.argv:
        import check_control1470 as ctl
        ctl.select()
    if 'boot' in sys.argv:
        import check_boot1470 as boot
        boot.test()
