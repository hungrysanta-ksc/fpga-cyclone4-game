"""Release the verified chapter-dialogue and checkpoint changes on the SH2 board."""
import json
import re
import struct
import zipfile
import zlib
from pathlib import Path

from package_mixed1068 import digest, passed, programmer, timing
from prepare_sh21082 import OUT, BASE

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_bytes())


def package():
    fit = OUT/'fit-shared'
    src = OUT/'board'
    compiled = Path(re.search(r'^Info: Project Name = (.+)/board\s*$',
                              (fit/'compile.log').read_text(), re.M)[1])
    inputs = {}
    for p in src.rglob('*'):
        if p.is_file() and p.suffix.lower() in ('.v','.sv','.vhd','.qpf','.qsf','.sdc','.qip','.hex','.mif'):
            rel=p.relative_to(src)
            assert p.read_bytes()==(compiled/rel).read_bytes(),rel
            inputs[rel.as_posix()]=digest(p.read_bytes())
    assert len(inputs)>40
    tested_sources=read(OUT/'full-inputs.json')
    assert tested_sources and all(inputs.get(n)==sha for n,sha in tested_sources.items())
    board = timing(fit)
    image, board['programmer'] = programmer(fit,fit,1082)
    old=read(ROOT/'analysis/nes-fire1081.json')['archives']
    launch=read(OUT/'menu.json')
    assert launch['menu_released'] and launch['stage_blocks']==1280
    tests={name:passed(OUT/file,marker) for name,file,marker in (
        ('plane_pairs','pair-test.log','PASS 1089'),
        ('retained','loader-fire_full_length.log','PASS mapper165 655360-byte'),
        ('stop','loader-normal.log','PASS cold validation'),
        ('partial_stop','bus-vsim.log','PASS physical PSRAM'),
        ('full_slot','full-vsim.log','PASS SH2 physical slot'))}
    hw=(OUT/'full-vsim.log').read_text(errors='replace')
    assert len(re.findall(r'^# PAIR field=\d+ fd=144 other=0 fine=0 exceptions=\s*0$',hw,re.M))>=2
    pictures=read(OUT/'bus-pixels.json')
    slots=read(OUT/'slot-links.json')
    assert len(pictures)==2 and all(row['reference_mismatches']==0 and
       all(row[m]['reconstructed_mismatches']==0 for m in old) for row in pictures.values())
    assert all(slots[m]['words']==2146 for m in old)
    results=dict(edition=1082,physical_retest_pending=True,board=board,source_sha256=inputs,
                 tests=tests,slot_links=slots,display=pictures,release_exit=launch,archives={})
    for mode, prior in old.items():
        previous=BASE/prior['zip']
        assert digest(previous.read_bytes())==prior['sha256']
        with zipfile.ZipFile(previous) as z:
            files={n:z.read('sd2snes/'+n) for n in prior['files']}
        assert {n:digest(b) for n,b in files.items()}==prior['files']
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert digest(fw)==launch['firmware_sha256'][mode]
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and size+512==len(fw)<=212992 and zlib.crc32(fw[512:])==crc==(inv^0xffffffff)
        for suffix,ext in [('progress','txt'),('game-last','txt'),('frame','bin'),('stop','bin')]:
            assert (f'nes-{suffix}-debug1082.{ext}'.encode() in fw)==(mode=='debug')
        files.update({'firmware.stm':fw,'nes-m165.bi3':image})
        manifest=dict(edition=1082,profile=mode,files={n:digest(b) for n,b in files.items()})
        target=OUT/f'NES-1082-{mode.upper()}-SD-ROOT.zip'
        tmp=target.with_suffix('.tmp')
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
            for n,b in files.items():
                z.writestr('sd2snes/'+n,b)
            z.writestr('manifest.json',json.dumps(manifest,indent=2))
            z.write(ROOT/'docs/nes-fire1082.ko.md','README-KO.txt')
        with zipfile.ZipFile(tmp) as z:
            assert z.testzip() is None
            assert set(z.namelist())=={'sd2snes/'+n for n in files}|{'manifest.json','README-KO.txt'}
            assert all(digest(z.read('sd2snes/'+n))==h for n,h in manifest['files'].items())
        tmp.replace(target)
        results['archives'][mode]=dict(zip=target.name,sha256=digest(target.read_bytes()),flash=len(fw),**manifest)
    (ROOT/'analysis/nes-fire1082.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    package()
