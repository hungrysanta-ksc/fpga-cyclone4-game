# SPDX-License-Identifier: MIT
"""Release gate for NROM replacement and paired SPI tests. No FPGA image changes."""
from unittest.mock import patch
from zipfile import ZipFile
from shutil import copyfile
from pathlib import Path
import json,sys
import package_galaga1303 as old
from package_galaga1303 import (REPO,read,passed,digest,archives,physical,linked,reload,retail,
                                GAMES,CARTS,rom,menu)
from stage_nes_slots1304 import link,root
from run_nes_joint1277 import probe

work=root(1304)

def verify_spi(edition):
    results={}
    for mode in ('debug','release'):
        elf=link(edition)/mode/'link/src/obj-nes-100/sd2snes.elf'
        sizes={208:8,209:255,210:8,211:8,224:20,225:259,232:20,233:105,234:7,235:7,112:8,115:8}
        for board in (0xa7,0x95,0x94):
            measurements={}
            for op,n in sizes.items():
                fast=op in (208,209,210,211,224,225,232,233,234) and (board==0x95 or (board==0xa7 and edition==1305))
                rate=probe(elf,op,n,board)[-1]
                assert rate==(5250000 if fast else 2625000),(edition,mode,board,op,rate)
                measurements[f'{op:02x}']=rate
            results[f'{mode}-{board:02x}']=measurements
    return results

def checks(edition):
    target=link(edition)
    spi=verify_spi(edition)
    print(edition,'SPI driver OK',flush=True)
    with patch.object(old,'LINK',target):
        stage=old.stage_check()
    linked(OUT=target,GAMES=GAMES,CARTS=CARTS,rom=rom)
    with patch.object(retail,'OUT',target):
        retail.long_run()
        retail.reset_exit(direct_gpio=True)
    print(edition,'ARM OK',flush=True)
    saved=(work/'galaga-gameplay.bin').read_bytes()
    assert saved==(old.ROOT/'galaga-gameplay.bin').read_bytes() and len(saved)==21264
    firmware={}
    restored={}
    for mode in ('debug','release'):
        fw=(target/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(fw)<=212992
        firmware[mode]=digest(fw)
        restored[mode]=reload('galaga',mode,saved,OUT=target,GAMES=GAMES,CARTS=CARTS,rom=rom)
        assert restored[mode]==digest(saved)
    game=dict(game='galaga',rom_crc32='0602f982',scene='Stage 1 NMI 985',saved_bytes=len(saved),
              saved_sha256=digest(saved),firmware=firmware,reloaded=restored,
              cold_load=True,continued=True,compared_pixels=61440,cpu_fetches=64)
    return dict(edition=edition,archives={},stage=stage,arm=read(target/'arm.json'),spi=spi,gameplay_roundtrips=[game])

def main():
    for f in (old.ROOT/'nr0').rglob('*'):
        if f.is_file():assert f.read_bytes()==(work/'nr0'/f.relative_to(old.ROOT/'nr0')).read_bytes()
    trace=passed('galaga','PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',work)
    assert sum('visible pixels=61440' in x for x in trace)==3
    passed('checkpoint','PASS cart SPI 2658 words each way',work)
    passed('replay-1303-galaga','PASS replay normal=224 blank=0 raw=0 clip=0 valid=1',work)
    assert (work/'galaga-pins.txt').read_bytes()==(old.ROOT/'galaga-pins.txt').read_bytes()
    log=(work/'spi01/sim.log').read_text()
    assert '# Errors: 0,' in log
    for p in range(16):assert f'# PASS phase={p} half_ps={190476 if p<8 else 95238}' in log
    proof=read(work/'linked.json')
    wire=read(work/'wire.json')
    for row in wire:
        assert row[1]['frames']==row[1]['ea']==150 and row[1]['stop'] and row[1]['identity']
        assert all(row[1][k]<row[0][k] for k in ['obj','e8','empty'])
    warm=read(work/'warm.json')
    faults=read(work/'fault.json')
    assert len(warm)==2 and len(faults)==4
    for a,b in warm:
        assert a['ack']==b['ack']==150 and all(b[k]<a[k] for k in ('obj','empty','e8'))
    assert all(set(v)=={'e8_crc','lend_crc','lend_stop'} for v in faults.values())
    previous=read(REPO/'analysis/nes-window1303.json')
    for mode,entry in previous['archives'].items():
        with ZipFile(old.ROOT/'handoff'/entry['zip']) as z:
            entry['files']=json.loads(z.read('manifest.json'))['files']
            assert entry['files']['nes-nr0.bi3']==previous['board_sha256']
    report=dict(baseline=physical(Path.home()/'Downloads',1303,''),spi_rtl_phases_per_rate=8,
                board=previous['board_sha256'],trace=trace,linked=proof,service_model=wire,warm_obj=warm,failures_injected=faults,builds={})
    for ed in (1304,1305):
        assert all(proof['cold_20_30'][str(ed)+m]['pixels_equal']==34406400 for m in ('debug','release'))
        report['builds'][ed]=checks(ed)
    menu(work,CARTS,settle=True,client_root=work.parent)
    for k in ('exit','resume','load','turbo'):
        assert 'PASS' in (work/f'menu-{k}.log').read_text(errors='replace')
    for ed,entry in report['builds'].items():
        archives(entry,old.ROOT/'handoff',link(ed),previous,{},'nes-slots1304')
        dst=root(ed)/'handoff'
        dst.mkdir(exist_ok=True)
        for mode,info in entry['archives'].items():
            files=info.pop('files')
            prev=previous['archives'][mode]['files']
            assert set(files)==set(prev) and {k for k in files if files[k]!=prev[k]}=={'firmware.stm'}
            assert not any('restore' in k.lower() or k.lower().endswith(('.nes','.sav','.nsv')) for k in files)
            copyfile(link(ed)/info['zip'],dst/info['zip'])
            assert digest((dst/info['zip']).read_bytes())==info['sha256']
        copyfile(REPO/'docs/nes-slots1304.ko.md',dst/'README-KO.txt')
    (REPO/'analysis/nes-window1304.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
