# SPDX-License-Identifier: MIT
"""Gate VRC4 stage-two captures and a matched pair of SD roots."""
import json,sys
from zipfile import ZipFile
from picture_boards1350 import picture,scene,consume,SCENES,OUT,PRIOR,TREE
from test_boards1350 import BASE,slot
from package_boards1311 import image,sha,package_pair,passed,REPO
from package_boards1320 import paths,ports
from prepare_boards1349 import NAME
from compare_cart120 import compare_picture
from check_boards1349 import GAMES,rom,CARTS,IMAGE
from check_nes_retail_return1054 import run


def read(path):
    return json.loads(path.read_bytes())


def placements():
    """Cross either SNES page without changing the stored guard or origin."""
    checks=0
    for base in range(64):
        def addr(x):
            col=(base+x)%64
            return (col//32)*1024+col%32
        for delta in range(32):
            page={addr(i):i for i in range(33)}
            for x in range(1,delta+1):
                assert addr(x)^1024 not in page
                page[addr(x)^1024]=page[addr(x)]
            for fine in range(8):
                # The span of visible columns for a 256-pixel viewport.
                for x in range(32+int(fine!=0)):
                    source=x+delta
                    assert page[addr(source)]==(source if source<=32 else source-32)
                checks+=1
    return checks


def setup(arm,core):
    prev=PRIOR/'trial01/fit'
    fit=image(arm,core,tree=TREE,filename=NAME,chr_sram=False)
    now=paths(core/'fit')
    assert ports(prev)==ports(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    for key,pair in paths(prev).items():
        assert all(i<=j for i,j in zip(now[key],pair,strict=True)),key
    assert (BASE/'sink-program.hex').read_bytes()==(core/TREE/'sink-program.hex').read_bytes()
    changed=[]
    for f in (core/TREE).rglob('*'):
        if f.is_file() and f.read_bytes()!=(BASE/f.relative_to(core/TREE)).read_bytes():
            changed.append(f.relative_to(core/TREE).as_posix())
    print(fit['LE'],fit['LAB'],fit['min_slack_ns'],changed,flush=True)
    (core/'setup.json').write_text(json.dumps(dict(fit=fit,rtl_changes=sorted(changed),
        unconstrained_setup_hold=now,arm_trial=arm.name,core_trial=core.name)))


def pictures(arm,core):
    ocean=['tmnt450','tmnt480','tmnt540']
    captures={}
    for key in ['tmnt300',*ocean,'tmnt600','tmnt720',*SCENES]:
        item=picture(arm,core,key)
        assert item['status'] in ('match','reference_diff'),key
        assert all(v['reconstructed_pixels']==57344 and not v['reconstructed_mismatches']
                   for v in item['plans'].values())
        ref=PRIOR/'trial01' if key in SCENES else OUT/'base'
        if key in ocean:scene(ref,key)
        if key in SCENES or key in ocean:
            assert compare_picture(core,key)==compare_picture(ref,key)
            item['new_reference_differences']=0
        if key in ('tmnt600','tmnt720'):
            assert (core/f'{key}-pins.txt').read_bytes()==(OUT/'restore04'/f'{key}-pins.txt').read_bytes()
        if item['reference_diff']:
            item['reference_coordinates']=[[x,y] for x,y,*_ in compare_picture(core,key)[1]]

        log=(core/f'replay-1350-{key}-vsim.log').read_text(errors='replace')
        item['translations']=next(s[2:] for s in log.splitlines() if s.startswith('# MAPS '))
        if 'scroll_next' not in (core/TREE/'nes_native_export203.sv').read_text():
            assert '# PASS raster export 224' in log
        if key in ocean:
            old=(ref/f'replay-1350-{key}-vsim.log').read_text(errors='replace')
            item['before']=next(s[2:] for s in old.splitlines() if s.startswith('# CAPTURE '))
            assert 'valid=0 errors=0000800' in item['before']
        captures[key]=item
    consume(arm,core,ocean)
    (core/'screens.json').write_text(json.dumps(captures,indent=2))


def package(arm,core):
    report=read(core/'setup.json')
    assert report['arm_trial']==arm.name and report['core_trial']==core.name
    prior=read(REPO/'analysis/nes-boards1349.json')
    restore=OUT/'restore04'
    for f in (restore/TREE).rglob('*'):
        if f.is_file():
            rel=f.relative_to(restore/TREE)
            if (core/TREE/rel).read_bytes()!=f.read_bytes():
                assert rel.name in ('nes_native_frame201.sv','nes_native_raster181.sv',
                                    'nes_native_compact181.sv','nes_native_export203.sv')
    assert (restore/'tmnt540-pins.txt').read_bytes()==(core/'tmnt540-pins.txt').read_bytes()
    for name in ('large','previous'):
        assert 'valid=0 errors=0000800' in (OUT/f'trial01/{name}-tmnt480-vsim.log').read_text(errors='replace')
    target=set(prior['installed_images'])
    report.update(column_placements=placements(),edition=1350,baseline=1349,installed_images=sorted(target),
                  pictures=read(core/'screens.json'),arm=read(arm/'checks.json'),
                  final_ack=read(core/'cpu-tmnt450.json'),file_choices=read(arm/'routes.json'),
                  geometry=read(arm/'geometry.json'),recent=read(arm/'recent.json'),
                  slot=dict(payload_bytes=len(slot()),generation=4,bidirectional=True,
                    quick=passed(restore,'tmnt540','SAVE STOP'),spi=passed(restore,'checkpoint','cart SPI'),
                    restore_pins=passed(restore,'slot','pin capture')),
                  scope='No hardware measurements. Mesen reconstructed from slot at NMI. Selected frames replayed via NES RTL, ARM planner and separately 65816. No continuous PPU or SD hardware claim.')
    assert (restore/'slot-pins.txt').read_bytes()==(OUT/'base/slot-pins.txt').read_bytes()
    assert (OUT/'trial04'/TREE/'sink-program.hex').read_bytes()==(core/TREE/'sink-program.hex').read_bytes()
    assert 'PASS SD checks' in (OUT/'checks06.log').read_text(errors='replace')
    assert 'PASS edge' in (core/'sim-job.log').read_text(errors='replace')
    report['menu']={k:next(line for line in (OUT/'trial04'/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=set(),target=target,filename=NAME,expected_count=37)
    for profile,entry in report['archives'].items():
        with ZipFile(OUT/'handoff'/entry['zip']) as z:
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            files=set(json.loads(z.read('manifest.json'))['files'])
            if profile!='release':continue
            for key,(name,_) in GAMES.items():
                args=dict(raw=rom(key).read_bytes(),image=IMAGE)
                assert run(CARTS[name][0],arm,1,installed=files,**args)['menu_released']
                assert run(CARTS[name][0],arm,1,installed=files-{NAME},**args)['rejected_before_start']
    (REPO/'analysis/nes-boards1350.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    for action in sys.argv[3:]:
        {'setup':setup,'pictures':pictures,'package':package}[action](*(OUT/t for t in sys.argv[1:3]))
