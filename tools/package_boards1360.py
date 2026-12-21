# SPDX-License-Identifier: MIT
"""Bind map overflow and physical slot checks to the final x5u image."""
from zipfile import ZipFile
import sys,json
from prepare_boards1360 import OUT,PRIOR,TREE,NAME
from prepare_boards1311 import REPO
from package_boards1311 import passed,sha,package_pair,timing
from package_boards1320 import ports,paths
from play_boards1359 import GAMES,CARTS,rom
from check_nes_retail_return1054 import run
from plan_cart1106 import fields
from rows_boards1360 import describe
from replay_boards1360 import check_split

SCENES='a b a56 a57 a58 a59 a60 a62 a63 a73'.split()

def read(p):
    return json.loads(p.read_bytes())

def package(arm,root):
    prior=read(REPO/'analysis/nes-boards1359.json')
    base=OUT/'base'
    fit=root/'fit'
    proof=read(root/'verified.json')
    assert all(proof[k]==v for k,v in timing(fit).items())
    assert ports(fit)==ports(PRIOR/'trial01/fit')
    def routes(p):
        return set((p/'outputs1327.tsv').read_text().splitlines())
    assert routes(fit)==routes(PRIOR/'probe') and len(routes(fit))==5608
    def digest(p):
        return {f.relative_to(p).as_posix():sha(f.read_bytes()) for f in p.rglob('*') if f.is_file()}
    old=digest(PRIOR/'trial01'/TREE)
    new=digest(root/TREE)
    assert old==digest(base/TREE) and new==digest(fit/'inputs')
    assert sorted(n for n in new if new[n]!=old[n])==['nes_native_compact181.sv','nes_rom_loader.sv']
    assert new.keys()==old.keys()
    assert (root/'fit/board.rbf').read_bytes() and sha((fit/'board.rbf').read_bytes())==proof['rbf_sha256']
    assert new['nes_native_compact181.sv']==digest(OUT/'trial01'/TREE)['nes_native_compact181.sv']
    result=dict(edition=1360,baseline=1359,installed_images=prior['installed_images'],fit=proof,
                trial=root.name,initial_setup_ns=-0.095,pin_endpoints=len(routes(fit)),unconstrained=paths(fit),
                arm=read(arm/'proof.json'),cpu=read(root/'cpu.json'),cases={},write_edges={},slots={},
                hardware_1359='6 game play and quick load passed. USA Castlevania III stopped updating on bat hit.',
                hardware_1360='pending')
    result['reference_split_frames']=check_split((OUT/'ppu.trace').read_bytes())
    assert result['arm']['release']['sha256']==prior['archives']['release']['flash_sha256']
    for k in SCENES:
        before=read(OUT/'before'/(k+'-picture.json'))
        after=read(arm/(k+'-picture.json'))
        pins=(root/(k+'-pins.txt')).read_bytes()
        assert pins==(base/(k+'-pins.txt')).read_bytes() and after['pin_sha256']==sha(pins)
        info=describe(root,k,1360)
        assert after['plans']['release']==after['plans']['debug']
        assert after['plans']['release']['reconstructed_mismatches']==0
        assert before['reference_diff']==after['reference_diff']==0 and after['status']=='match'
        if info['spill']:
            assert before['status']=='capture_rejected' and 'errors=0000800' in before['capture']
        else:
            assert fields(k,OUT=base,edition=1359)==fields(k,OUT=root,edition=1360)
            assert before==after
        result['cases'][k]=dict(before=before['capture'],after=after,**info)
    assert result['cases']['a73']['spill']==[221,222,223]
    for k in ['a','b']:
        result['slots'][k]=dict(core=passed(base,k,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                                spi=passed(root,k+'-checkpoint','cart SPI 2785 words each way'))
    assert len(fields('limit7',OUT=root,edition=1360)[7])==7*256
    for k in ('limit8','short'):
        assert not any(fields(k,OUT=root,edition=1360))
    result['capacity']={k:passed(root,'replay-1360-'+k,'replay') for k in ('limit7','limit8','short')}
    result['other_captures']={}
    for k in ('castle','stairs','n5940','n7200','knight2','knight3','dream','danpei2','slot'):
        assert fields(k,OUT=root,edition=1360)==fields(k,OUT=PRIOR/'trial01',edition=1359)
        result['other_captures'][k]=passed(root,'replay-1360-'+k,'replay')
    result['boundary']=passed(root,'boundary','dual-clock geometry 36 starts 36 retained resumes 36 revoked restarts')
    result['addresses']=passed(root,'addresses','MMC5 5111808 loader')
    for name in ('ex5h','ex5w','m5g','m5p'):
        result['write_edges'][name]=[passed(root,'writes-'+name,f'{32*((1<<CARTS[name][1])+(1<<CARTS[name][2]))//65536} boundary writes'),
                                     passed(root,'boot-'+name,'1359 debug')]
    result['menu']={k:next(l for l in (root/f'menu-{k}.log').read_text(errors='replace').splitlines() if l.startswith('PASS ')) for k in ('load','exit','resume','turbo')}
    result['scope']='Same checkpoint/PPU source as 1359. 2 original loads and 8 Mesen NMI samples. Separate real ARM plan and 65816 queue replay with fixture tile bytes. Virtual FAT and modeled GPIO. No hardware FPS or continuous hardware play claim.'
    target=set(result['installed_images'])
    package_pair(arm,root,result,work=OUT,source=PRIOR,archives=prior['archives'],retired=set(),target=target,
                 filename=NAME,expected_count=31,unchanged_firmware=('release',))
    for mode,item in result['archives'].items():
        with ZipFile(OUT/'handoff'/item['zip']) as z:
            files=set(json.loads(z.read('manifest.json'))['files'])
            assert len(z.namelist())==len(files)+2 and not any('restore' in n.lower() for n in z.namelist())
            if mode=='release':
                for key,(board,_) in GAMES.items():
                    args=dict(raw=rom(key).read_bytes(),image='/sd2snes/'+NAME)
                    assert run(CARTS[board][0],arm,1,installed=files,**args)['menu_released']
                    assert run(CARTS[board][0],arm,1,installed=files-{NAME},**args)['rejected_before_start']
    (REPO/'analysis/nes-boards1360.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print(result['archives'])

if __name__=='__main__':package(*(OUT/v for v in sys.argv[1:]))
