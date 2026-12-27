# SPDX-License-Identifier: MIT
"""Gate 1424 on the actual ARM loaders, placed images and gameplay round trips."""
import json,re,sys
from zipfile import ZipFile,ZIP_DEFLATED
from play_cart1424 import REPO,OUT,rom
from arm_cart1424 import BASE,GAMES
from image_cart1424 import TRIALS,ARM
from package_boards1311 import decode,sha
from check_cart1424 import saves
from v73_cart1424 import AXD
from cvmetroid_cart1424 import TB,verify_source
from bubble_cart1424 import report

SCENES={'alien':'mnplay/alien1200','astro':'sim01/astro1200','dx':'sim01/dx1200',
        'sai':'sim01/sai1200','spartan':'sim01/spartan1200','sala':'cvsim01/sala1200',
        'metroid':'cvsim01/metroid1350','dizzy':'cvsim01/dizzy1200','bubble':'bubble/primary/bubble1350'}
BEGIN=dict(alien=78,astro=82,dx=82,sai=66,spartan=70,sala=2,metroid=2,dizzy=30,bubble=70)
REUSED={'axd':AXD,'tb':TB,'m36':OUT.parent/'nes-window1361/trial01/m36'}

def scene(game):
    base=SCENES[game]
    chip,name,words=GAMES[game]
    loc=OUT/base
    log=loc.with_name(loc.name+'-vsim.log').read_text(errors='replace')
    assert '# Errors: 0,' in log and '** Fatal:' not in log
    m=re.search(r'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels PRG=(\d+) CHR=(\d+)',log)
    colors=re.findall(r'Game restored=1 visible pixels=61440 distinct_colors=(\d+)',log)
    assert m and colors and int(colors[-1])>=2,game
    slot=loc.with_name(loc.name+'-gameplay.bin').read_bytes()
    assert len(slot)==8*words
    source=REUSED[name] if name in REUSED else OUT/TRIALS[name]/name
    sim=loc.parent/{'v73':'axu','tb':'m1'}.get(name,name)
    for f in source.rglob('*'):
        if f.is_file():assert f.read_bytes()==(sim/f.relative_to(source)).read_bytes(),f
    saves(ARM,game,base)
    return dict(reference_nmi=int(loc.name[len(game):]),cpu_fetches=64,replayed_pixels=61440,
                slot_bytes=len(slot),distinct_colors=int(colors[-1]),prg_reads=int(m[1]),
                chr_reads=int(m[2]),battery=bool(rom(game).read_bytes()[6]&2),
                arm_fat_reload=['debug','release'])

def directed():
    results={}
    for tree,names in [('jh',['boot-sai','boot-spartan','jhtest']),('v73',['boot-axd','boot-v73','irq']),
                       ('mn4',['mnboot','mnregs'])]:
        for name in names:
            log=(OUT/TRIALS[tree]/(name+'-vsim.log')).read_text(errors='replace')
            assert '# Errors: 0,' in log and '** Fatal:' not in log,name
            results[name]=[line[2:] for line in log.splitlines() if line.startswith('# PASS')][-1]
    args=json.loads((OUT/TRIALS['mn4']/'begin.json').read_bytes())
    old,new=(set(args[x]['arguments']) for x in ('mn4_old','mn4'))
    assert len(old)==18 and new==old|{78,79} and len(new)==20
    results['MN4_added']=sorted(new-old)
    return results

def boards(info):
    updates={}
    for name,trial in TRIALS.items():
        folder=OUT/trial
        item='nes-'+name+'.bi3'
        blob=(folder/item).read_bytes()
        result=json.loads((folder/'verified.json').read_bytes())
        assert sha(blob)==result['image_sha256'] and decode(blob)==(folder/'fit/board.rbf').read_bytes()
        assert result['min_slack_ns']>=0 and result['STA_checks']==57
        updates[item]=blob
        info['boards'][name]=result
    return updates

def archive(info,updates,mode):
    name=f'NES-1424-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(BASE.parent/'handoff'/name.replace('1424','1423')) as src:
        files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        assert json.loads(src.read('manifest.json'))['files']=={n:sha(d) for n,d in files.items()}
    assert set(files)&updates.keys()=={'nes-mn4.bi3','nes-cs1.bi3'}
    for tree in ('axd','m36'):
        n='nes-'+tree+'.bi3'
        assert files[n]==(REUSED[tree].parent/n).read_bytes()
    verify_source()
    assert sha(decode(files['nes-tb.bi3']))==json.loads((REPO/'analysis/nes-cart1092.json').read_bytes())['boards']['tb']['rbf_sha256']
    files.update(updates)
    files['firmware.stm']=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
    assert len(files['firmware.stm'])==info['arm']['alien'][mode]<=212992
    assert len([k for k in files if k.startswith('nes-')])==37
    assert all(f'nes-{tree}.bi3' in files for _,tree,_ in GAMES.values())
    hashes={n:sha(d) for n,d in files.items()}
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    if mode=='release':
        with ZipFile(out/name.replace('RELEASE','DEBUG')) as z:
            base=json.loads(z.read('manifest.json'))['files']
        assert {k for k in hashes if hashes[k]!=base[k]}=={'firmware.stm','nes-chrram.bi3'}
    note='디버그판은 60초에 자동 종료됩니다. debug1424 로그 4개를 확인하세요.' if mode=='debug' else '배포판은 60초 제한 없이 플레이할 수 있습니다.'
    guide=f"""NES 1424 {mode}
{note}
기존 세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
기존 .nes 파일을 선택하세요. 버블보블은 START를 누르기 전에 타이틀이 뜨는지 확인하세요.
게임에 들어가서 L+R로 메뉴를 열고 빈 슬롯에 SAVE STATE를 실행하세요.
이동 후 LOAD STATE로 돌아온 뒤 EXIT TO MENU를 선택하세요. 재실행 후 같은 슬롯도 확인하세요.
아스트로 닌자 맨 두 판본은 일반 저장도 확인하세요. 사라만다는 스크롤과 화면 분할을 확인하세요.
"""
    with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for n,d in files.items():z.writestr('sd2snes/'+n,d)
        z.writestr('manifest.json',json.dumps(dict(edition=1424,profile=mode,files=hashes),indent=2))
        z.writestr('README-KO.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(out/name) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)+2
        for n,d in files.items():assert z.read('sd2snes/'+n)==d
    info['archives'][name]=sha((out/name).read_bytes())

def package():
    info=dict(edition=1424,baseline=1423,boards={},arm={},routes={},archives={},directed=directed())
    compare=json.loads((OUT/'differential/native02/summary.json').read_bytes())
    assert compare['trial']==ARM.name and compare['totals']['cases']==28512837
    assert not any(compare['totals'][k] for k in ('lost','unexpected','reassigned','compact_diff'))
    for mode in ('debug','release'):
        assert compare['sha256']['compact']==sha((ARM/mode/'link/src/nes_cartridge_header.h').read_bytes())
    info['headers']=compare
    info['retained']=json.loads((ARM/'retained.json').read_bytes())
    assert len(info['retained'])==14
    probe=json.loads((OUT/'axprobe/summary.json').read_bytes())
    assert not probe['shipping'] and probe['min_slack_ns']<0
    info['excluded_axd_vrc3']=probe
    updates=boards(info)
    info['bubble']=report(ARM)
    for game,(code,tree,words) in GAMES.items():
        checks=json.loads((ARM/(game+'-check.json')).read_bytes())
        assert checks['retail']['menu_released'] and checks['retail']['sd_writes']==0
        for fast,mode in enumerate(('debug','release')):
            trace=(ARM/f'{game}-{mode}.spi').read_bytes()
            assert next(trace[i+4] for i in range(0,len(trace),8) if trace[i]==0x60)==BEGIN[game]+fast
        info['arm'][game]=dict(board=tree,id=code,words=words,begin=BEGIN[game],**checks,**scene(game))
    for mode in ('debug','release'):
        routes=json.loads((ARM/f'{mode}-routes.json').read_bytes())
        assert not routes['changed'] and routes['new_negative_headers']==60
        info['routes'][mode]=routes
        archive(info,updates,mode)
    (OUT/'handoff/SHA256.txt').write_text(''.join(f'{digest}  {name}\n' for name,digest in info['archives'].items()))
    (REPO/'analysis/nes-cart1424.json').write_bytes((json.dumps(info,indent=2)+'\n').encode())
if __name__=='__main__':
    if sys.argv[1:]:
        for game in sys.argv[1:]:print(scene(game),flush=True)
    else:package()
