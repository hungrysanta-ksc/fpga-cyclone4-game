# SPDX-License-Identifier: MIT
from prepare_cart1464 import OLD,NEW,OUT,TARGETS
from pathlib import Path
from loader_cart1102 import run
import re,sys

def report(log):
    print('\n'.join(s for s in log.splitlines() if '# PASS' in s),flush=True)

def mother():
    for name,src in [('old',OLD),('new',NEW)]:
        text=(src/'rtl/nes.v').read_text()
        gate=text[text.index('wire sprite_wait;'):text.index('assign refresh    = corepause_active')]
        hold=text[text.index('module nes_sprite_wait1069'):]
        demand=re.search(r'assign ppumem_addr  = .*?;',text)[0]
        preview=re.search(r'\.game158_preview_write\((.*?)\)',text)[1]
        tb=Path('tools/mother_cart1464.sv').read_text().replace('@GATE@',gate).replace('@DEMAND@',demand)
        tb=tb.replace('@LEGACY@',str(int(src==OLD))).replace('@PREVIEW@',preview)
        cart=(src/'cart_nrom.sv').read_text()
        tb=(src/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+cart+'\n'+tb+hold
        report(run(name,src,'test1464',tb,'nes_rom_service',OUT=OUT))
    # Keep actual physical ROM arbitration, the 1458 deadline guards and STOP.
    original=Path('tools/mother_fps1463.py').read_text()
    original=original[original.index('core='):]
    scope=dict(b=NEW,OUT=OUT,Path=Path,run=run,__file__=str(Path('tools/mother_fps1463.py').resolve()))
    exec(original,scope)


def flash():
    palette=None
    for key in ['cb387002','3b0f3aa5']:
        lines=[l.split() for l in (OUT/('flash'+key+'.trace')).read_text().splitlines()]
        scene=lines[108:172]
        assert [l[1] for l in scene]==['1f','1e']*32
        assert len(set(l[5] for l in scene))==1
        assert palette is None or scene[0][5]==palette
        palette=scene[0][5]
    for k in ['old-m5f',*TARGETS]:
        b=OUT/k/('compact' if k=='chrram-debug' else 'board')
        old=k.startswith('old')
        if old:
            from image_fps1462 import fit_for
            b=fit_for('m5f')/'inputs'
        live=(b/'nes_live_joint.sv').read_text()
        code=Path('tools/flash_cart1464.sv').read_text()
        if not old:assert code in live and '.display_mask(mask1464)' in live
        tb=Path('tools/flash_test1464.sv').read_text().replace('@FILTER@',code if not old else 'wire [7:0] mask1464=native_display_mask;')
        tb=tb.replace('@OLD@',str(int(old))).replace('@PALETTE@',bytes.fromhex(palette)[::-1].hex())
        log=run('blink-'+k,b,'flash_test',tb,'nes_native_raster181',OUT=OUT)
        assert log.count('# PASS stride=')==10
        print(k,flush=True)
        report(log)

if __name__=='__main__':
    mother()
    flash()
