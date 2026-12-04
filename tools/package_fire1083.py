"""Pair the routed SH2 battle fix with the debug and release images verified on this build."""
import json
import re
import struct
import zipfile
import zlib
from pathlib import Path

from package_mixed1068 import digest, passed, programmer, timing
from prepare_sh21083 import OUT, BASE
from test_fire1081 import ROOT


def read(path):
    return json.loads(path.read_bytes())


def edge_rows():
    rows={}
    for phase in ('phase1','phase2'):
        for offset in (-1,0,3,5,6,7):
            for edition in (1082,1083):
                path=OUT/f'edge-{edition}-{phase}-{offset}.log'
                line=passed(path,'EDGE grant=')
                entry=dict(item.split('=') for item in line.split()[1:])
                assert int(entry['grant'])>=0
                key=f'{edition}-{phase}-{offset}'
                if edition==1083:
                    passed(path,'PASS SH2 inspected both')
                    assert entry['old_page_reads']=='0'
                    assert int(entry['grant'])<=int(entry['response'])<=int(entry['deadline'])
                elif offset==7:
                    passed(path,'PASS reproduced physical STOP')
                    assert entry['context']==read(OUT/'links.json')['hardware']['fault_context']
                rows[key]=entry
    return rows


def package():
    fit=OUT/'fit-ale'
    src=OUT/'board'
    qdir=Path(re.search(r'^Info: Project Name = (.+)/board\s*$',(fit/'compile.log').read_text(),re.M)[1])
    prior=read(ROOT/'analysis/nes-fire1082.json')
    hashes={}
    for name,old in prior['source_sha256'].items():
        data=(src/name).read_bytes()
        assert data==(qdir/name).read_bytes(),name
        hashes[name]=digest(data)
    assert [n for n in hashes if hashes[n]!=prior['source_sha256'][n]]==['cart_nrom.sv']
    full_inputs=read(OUT/'full-inputs.json')
    assert full_inputs['cart_nrom.sv']==hashes['cart_nrom.sv']
    assert all(hashes[n]==h for n,h in full_inputs.items())
    tests={n:passed(OUT/file,mark) for n,file,mark in (
        ('full_slot','full-vsim.log','PASS SH2 physical slot'),
        ('partial_stop','bus-vsim.log','PASS physical PSRAM'),
        ('pins','fire165_pins1081.log','PASS mapper165 pins'),
        ('outstanding','fire165_pending1081.log','PASS mapper165 outstanding'),
        ('battle_route','route-map.log','PASS Fire Emblem battle map'),
        ('chapter','fire1081_chapter.log','PASS Chapter 1 CHR pins'))}
    assert '80976 reads across 4 fields' in tests['battle_route']
    trace=(OUT/'battle.tsv').read_text()
    assert trace.rstrip().endswith('END')
    reference={}
    for logical,x,physical in (('1fd1',117,'01fd1'),('1fd9',119,'02fd9')):
        fields=[int(f) for f in re.findall(rf'^CHR (\d+) 1 {x} {logical} 57 {physical}$',trace,re.M)]
        assert fields and min(fields)==118 and 359 in fields
        reference[logical]=dict(first_field=min(fields),last_field=max(fields),matches=len(fields),ppu_cycle=x,chr_offset=physical)
    links=read(OUT/'links.json')
    assert links['hardware']['slot_crc']==0x72623308 and links['menu']['menu_released']
    restored_map=read(OUT/'bus-pixels.json')
    assert len(restored_map)==2
    for row in restored_map.values():
        assert row['reference_mismatches']==0
        for mode in ('debug','release'):
            assert row[mode]['reconstructed_pixels']==57344 and row[mode]['reconstructed_mismatches']==0
    result=dict(edition=1083,hardware_retest_pending=True,board=timing(fit),tests=tests,
        edges=edge_rows(),reference=reference,restored_map=restored_map,arm=links,source_sha256=hashes,archives={})
    image, result['board']['programmer']=programmer(fit,fit,1083)
    for mode,old in prior['archives'].items():
        prev=BASE/old['zip']
        assert digest(prev.read_bytes())==old['sha256']
        with zipfile.ZipFile(prev) as archive:
            files={name:archive.read('sd2snes/'+name) for name in old['files']}
        assert {n:digest(b) for n,b in files.items()}==old['files']
        if mode=='debug':
            files['firmware.stm']=(OUT/'debug/link/src/obj-nes-100/firmware.stm').read_bytes()
        fw=files['firmware.stm']
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert len(fw)==512+size<=212992 and fw[:4]==b'STM3' and zlib.crc32(fw[512:])==crc==(inv^0xffffffff)
        assert digest(fw)==links[mode]['sha256']
        for kind,ext in (('frame','bin'),('stop','bin'),('progress','txt'),('game-last','txt')):
            assert (f'nes-{kind}-debug1083.{ext}'.encode() in fw)==(mode=='debug')
        files['nes-m165.bi3']=image
        manifest=dict(edition=1083,profile=mode,files={n:digest(b) for n,b in files.items()})
        target=OUT/f'NES-1083-{mode.upper()}-SD-ROOT.zip'
        temp=target.with_suffix('.tmp')
        with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
            for n,b in files.items():
                z.writestr('sd2snes/'+n,b)
            z.writestr('manifest.json',json.dumps(manifest,indent=2))
            z.write(ROOT/'docs/nes-fire1083.ko.md','README-KO.txt')
        with zipfile.ZipFile(temp) as z:
            assert z.testzip() is None
            assert set(z.namelist())=={'sd2snes/'+n for n in files}|{'manifest.json','README-KO.txt'}
            assert all(digest(z.read('sd2snes/'+n))==h for n,h in manifest['files'].items())
        temp.replace(target)
        result['archives'][mode]=dict(zip=target.name,sha256=digest(target.read_bytes()),flash=len(fw),**manifest)
    (ROOT/'analysis/nes-fire1083.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    package()
