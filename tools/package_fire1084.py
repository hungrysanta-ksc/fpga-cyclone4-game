"""Validate the Fire Emblem battle-read boundary and compose both 1084 SD roots."""
import argparse
import json
import re
import shutil
import struct
import zipfile
import zlib
from pathlib import Path

from check_fire1082 import pictures
from check_fire1083_battle import ROOT
from package_mixed1068 import digest, passed, programmer, timing
from prepare_sh21084 import BASE, OUT
from prepare_sh21082 import OUT as RELEASE
from report_fire1083 import links


def hardware(folder):
    stop=(folder/'nes-stop-debug1083.bin').read_bytes()
    assert len(stop)==328 and stop[22]==stop[32]==1 and stop[41]==2
    def word(offset):
        hi,lo=struct.unpack_from('<II',stop,offset)
        return (hi<<32)|lo
    context,ppu=word(12),word(24)
    assert context==0xe200c3916a21c8b5 and ppu==0x069d880022d6d6d6
    frame=(folder/'nes-frame-debug1083.bin').read_bytes()
    magic,edition,_,identity,serial,crc=struct.unpack_from('<6I',frame)
    assert (magic,edition,identity,serial,crc)==(0x31364d44,1083,0x885f3408,4,0x72623308)
    final=(folder/'nes-game-last-debug1083.txt').read_text().split()
    assert {'rom=2','frames=4470','gen=4473','stop=1','base=1'}<=set(final)
    return dict(fault_context=f'{context:016x}',ppu=f'{ppu:016x}',slot_crc=crc,serial=serial)


def package():
    prior=json.loads((ROOT/'analysis/nes-fire1083.json').read_bytes())
    fit=OUT/'fit-pattern'
    results=dict(edition=1084,physical_retest_pending=True,board=timing(fit),
                 edge_columns=['bank_change_tick','cpu_request_tick','case','sample_elapsed_ticks',
                               'extra_wait_ticks','service_fault','matches_hardware_context'],
                 cases={0:'recorded BG address',1:'other tile',2:'no response',4:'upper plane',
                        5:'incorrect response tag',6:'third CPU divider phase'},edge={})
    compiled=Path(re.search(r'^Info: Project Name = (.+)/board\s*$',(fit/'compile.log').read_text(),re.M)[1])
    hashes={}
    for name in prior['source_sha256']:
        content=(OUT/'board'/name).read_bytes()
        assert content==(compiled/name).read_bytes(),name
        hashes[name]=digest(content)
    assert {name for name in hashes if hashes[name]!=prior['source_sha256'][name]}=={'rtl/ppu.sv','rtl/nes.v'}
    full=json.loads((OUT/'full-inputs.json').read_bytes())
    assert all(full[name]==hashes[name] for name in ('rtl/ppu.sv','rtl/nes.v','nes_rom_service.sv','cart_nrom.sv'))
    results['source_sha256']=hashes
    for edition in (1083,1084):
        for phase,suffix in ((1,''),(2,'-phase2')):
            log=OUT/f'edge-nes-fire{edition}-vsim{suffix}.log'
            result=passed(log,'PASS background ROM deadline matrix')
            rows=re.findall(r'^# BG_EDGE change=(-?\d+) contender=(-?\d+) kind=(\d+) sample=(\d+) wait=(\d+) fault=(\d+) same=(\d+)',log.read_text(),re.M)
            assert len(rows)==41
            bus_lines=[line[2:] for line in log.read_text().splitlines() if line.startswith('# BUS ')]
            assert bus_lines
            results['edge'][f'{edition}-phase{phase}']=dict(summary=result,rows=[list(map(int,r)) for r in rows],bus=bus_lines)
    for phase in (1,2):
        old=results['edge'][f'1083-phase{phase}']['rows']
        new=results['edge'][f'1084-phase{phase}']['rows']
        for before,after in zip(old,new):
            assert before[:3]==after[:3]
            if before[2] in (2,5):
                assert after[4:6]==[15,1]
            else:
                assert after[5]==0 and after[3]-before[3]==after[4]
                assert after[4]==(4 if before[5] else 0)
        assert sum(r[6] for r in old if r[2]==0)==27
        assert any(r[0]==-1 and r[1]>=0 and r[6] for r in old)
        assert any(r[0]>=0 and r[1]==-1 and r[6] for r in old)
    results['partial_stop']=passed(OUT/'bus-vsim.log','PASS physical PSRAM')
    results['slot']=passed(OUT/'full-vsim.log','PASS SH2 physical slot')
    for i in range(1,9):
        shutil.copyfile(BASE/f'battle-{i}.ppm',OUT/f'battle-{i}.ppm')
    pictures(bus=True,out=OUT,prefix='battle',release=RELEASE)
    results['pixels']=json.loads((OUT/'bus-pixels.json').read_bytes())
    results['arm']=json.loads((OUT/'links.json').read_bytes())
    assert results['arm']['menu']['menu_released']
    image,results['programmer']=programmer(fit,fit,1084)
    results['archives']={}
    for mode,old in prior['archives'].items():
        source=BASE/old['zip']
        assert digest(source.read_bytes())==old['sha256']
        with zipfile.ZipFile(source) as z:
            files={n:z.read('sd2snes/'+n) for n in old['files']}
        assert {n:digest(b) for n,b in files.items()}==old['files']
        files['nes-m165.bi3']=image
        if mode=='debug':
            files['firmware.stm']=(OUT/'debug/link/src/obj-nes-100/firmware.stm').read_bytes()
        fw=files['firmware.stm']
        size,crc,inverse=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and zlib.crc32(fw[512:])==crc==(inverse^0xffffffff)
        assert digest(fw)==results['arm'][mode]['sha256']
        for kind,ext in (('game-last','txt'),('progress','txt'),('stop','bin'),('frame','bin')):
            assert (f'nes-{kind}-debug1084.{ext}'.encode() in fw)==(mode=='debug')
        manifest=dict(edition=1084,profile=mode,files={n:digest(b) for n,b in files.items()})
        target=OUT/f'NES-1084-{mode.upper()}-SD-ROOT.zip'
        temp=target.with_suffix('.tmp')
        with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
            for n,b in files.items():
                z.writestr('sd2snes/'+n,b)
            z.writestr('manifest.json',json.dumps(manifest,indent=2))
            z.write(ROOT/'docs/nes-fire1084.ko.md','README-KO.txt')
        with zipfile.ZipFile(temp) as z:
            assert z.testzip() is None and set(z.namelist())=={'sd2snes/'+n for n in files}|{'manifest.json','README-KO.txt'}
            assert {n:digest(z.read('sd2snes/'+n)) for n in files}==manifest['files']
        temp.replace(target)
        results['archives'][mode]=dict(zip=target.name,sha256=digest(target.read_bytes()),flash=len(fw),**manifest)
    (ROOT/'analysis/nes-fire1084.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-arm',type=Path)
    args=parser.parse_args()
    if args.check_arm:
        links(args.check_arm,debug=OUT,release=RELEASE,hardware=hardware(args.check_arm))
    else:
        package()
