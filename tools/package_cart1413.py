# SPDX-License-Identifier: MIT
"""Combine validated 1413 images with the 1412 SD archive, without ROMs or slots."""
from zipfile import ZipFile,ZIP_DEFLATED
import json,re,sys
from play_cart1413 import REPO,OUT,OLD
from arm_cart1413 import GAMES
from image_cart1413 import TRIALS,decode,sha
from check_cart1413 import saves
from test_cart1413 import TRIAL
from scenes_cart1413 import SCENES as TARGETS

ARM=OUT/'arm02'
SCENES={'dds':'sim2/dds2400','dds2':'sim3/dds24200','madara':'sim3/madara5400',
        'ff':'sim2/dqk','metal':'sim2/metal5502','ast':'sim2/ast4552','ten':'sim2/ten5503'}
BEGIN=dict(dds=82,metal=90,ast=70,ff=2,dds2=2,ten=2,madara=2)

def verify_scene(game):
    base=SCENES[game]
    path=OUT/(base+'-vsim.log')
    log=path.read_text(errors='replace')
    assert '# Errors: 0,' in log and '** Fatal:' not in log
    assert 'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels' in log
    colors=re.findall('Game restored=1 visible pixels=61440 distinct_colors=([0-9]+)',log)
    assert colors and int(colors[-1])>=2
    slot=(OUT/(base+'-gameplay.bin')).read_bytes()
    assert len(slot)==8*GAMES[game][2]
    name=GAMES[game][1]
    ref=OUT/TRIAL[game]/name
    sim=path.parent/('mx195u' if name=='mxr' else name)
    for src in ref.rglob('*'):
        if src.is_file():
            assert src.read_bytes()==(sim/src.relative_to(ref)).read_bytes(),src
    if name!='ms':assert TRIAL[game]==TRIALS[name]
    match=re.search(r'64 fetches 61440 pixels PRG=(\d+) CHR=(\d+)',log)
    assert match
    saves(ARM,game,base)
    return dict(reference_nmi=TARGETS[game][0],prg_reads=int(match[1]),
                chr_reads=int(match[2]),slot_bytes=len(slot),replayed_pixels=61440,
                distinct_colors=int(colors[-1]),cpu_fetches=64,arm_fat_reload=['debug','release'])

def directed():
    tests={k:OUT/TRIALS['mxr']/f'boot-{k}-vsim.log'
           for k in ('192','dds','metalv','mx195','mx195s')}
    tests.update(irq5=OUT/TRIALS['m5f']/'irq5-vsim.log',
                 boot5=OUT/TRIALS['m5f']/'boot-m5-vsim.log',
                 boot26=OUT/TRIALS['v26']/'loader-v26-vsim.log',
                 v26=OUT/'v26unit-vsim.log',
                 n19=OUT/TRIALS['n19r']/'n19-bank-vsim.log',
                 boot19=OUT/TRIALS['n19r']/'loader-n19r-vsim.log',
                 boot268=OUT/TRIALS['cool']/'loader-cool268-vsim.log',
                 palette=OUT/'cool-palette2/vsim.log')
    results={}
    for name,source in tests.items():
        log=source.read_text(errors='replace')
        assert '# Errors: 0,' in log and '** Fatal:' not in log,source
        passed,=[l[2:] for l in log.splitlines() if l.startswith('# PASS')]
        results[name]=passed
    return results

def package():
    out=OUT/'handoff'
    info=dict(edition=1413,baseline=1412,boards={},arm={},routes={},archives={})
    info['directed']=directed()
    info['recent_routes']=json.loads((ARM/'recent.json').read_bytes())
    assert set(info['recent_routes'].values())=={'b153','m5j','m5a','fk','bnd','axd'}
    updates={}
    for tree,trial in TRIALS.items():
        name=f'nes-{tree}.bi3'
        final=OUT/trial
        data=(final/name).read_bytes()
        result=json.loads((final/'verified.json').read_bytes())
        assert sha(data)==result['image_sha256'] and decode(data)==(final/'fit/board.rbf').read_bytes()
        assert result['min_slack_ns']>=0 and result['STA_checks']==57
        info['boards'][tree]=result
        updates[name]=data
    for game,(code,tree,words) in GAMES.items():
        checks=json.loads((ARM/(game+'-check.json')).read_bytes())
        assert checks['retail']['menu_released'] and checks['retail']['sd_writes']==0
        for fast,mode in enumerate(('debug','release')):
            trace=(ARM/f'{game}-{mode}.spi').read_bytes()
            assert next(trace[i+4] for i in range(0,len(trace),8) if trace[i]==0x60)==BEGIN[game]+fast
        info['arm'][game]=dict(board=tree,id=code,words=words,**checks,**verify_scene(game))
    out.mkdir(exist_ok=True)
    controls=json.loads((OUT/'coollegacy01/legacy.json').read_bytes())
    assert len(controls['games'])==6
    for mode in ('debug','release'):
        routes=json.loads((ARM/f'{mode}-routes.json').read_bytes())
        assert not routes['changed'] and routes['negative_headers']==39
        info['routes'][mode]=routes
        name=f'NES-1413-{mode.upper()}-SD-ROOT.zip'
        with ZipFile(OLD/'handoff'/name.replace('1413','1412')) as src:
            files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
            assert json.loads(src.read('manifest.json'))['files']=={n:sha(d) for n,d in files.items()}
        assert set(files)&set(updates)=={'nes-mxr.bi3'}
        assert files['nes-ms.bi3']==(OUT/TRIAL['ast']/'nes-ms.bi3').read_bytes()
        files.update(updates)
        files['firmware.stm']=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(files['firmware.stm'])==checks[mode]<=212992
        assert sha(files['firmware.stm'])==controls['links'][mode]
        assert len([k for k in files if k.startswith('nes-')])==35
        assert all(f'nes-{tree}.bi3' in files for _,tree,_ in GAMES.values())
        hashes={n:sha(d) for n,d in files.items()}
        if mode=='debug':base=hashes
        else:assert {k for k in hashes if hashes[k]!=base[k]}=={'firmware.stm','nes-chrram.bi3'}
        note='디버그판은 실행 후 60초에 자동으로 종료됩니다. 파일명에 debug1413이 들어간 로그 4개를 확인하세요.' if mode=='debug' else '배포판은 60초 제한 없이 플레이할 수 있습니다.'
        install=f"""NES 1413 {mode}
{note}
기존 세이브를 백업하고 ZIP 하나의 sd2snes 폴더를 SD 루트에 덮어쓰세요. 두 판본을 섞지 마세요.
기존 .nes 파일을 직접 선택하세요. L+R로 메뉴를 열어 SAVE STATE로 빈 슬롯에 저장한 뒤 캐릭터를 움직이거나 대화를 넘겨 보세요.
LOAD STATE로 복귀한 뒤 EXIT TO MENU를 선택하세요. 다시 게임을 실행해 같은 슬롯을 확인하세요.
FF3는 전투 화면 위아래, 메탈맥스는 이름 입력 뒤 마을, 천지를 먹다 2는 궁전 대화 화면을 집중 확인하세요.
"""
        with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as dest:
            for key,data in files.items():dest.writestr('sd2snes/'+key,data)
            dest.writestr('manifest.json',json.dumps(dict(edition=1413,profile=mode,files=hashes),indent=2))
            dest.writestr('README-KO.txt',install.replace('\n','\r\n').encode('utf-8-sig'))
        with ZipFile(out/name) as z:
            assert z.testzip() is None and len(z.namelist())==len(files)+2
            for key,data in files.items():assert z.read('sd2snes/'+key)==data
        info['archives'][name]=sha((out/name).read_bytes())
    (out/'SHA256.txt').write_text(''.join(f'{digest}  {name}\n' for name,digest in info['archives'].items()))
    (REPO/'analysis/nes-cart1413.json').write_bytes((json.dumps(info,indent=2)+'\n').encode())

if __name__=='__main__':
    if sys.argv[1:]:
        for game in sys.argv[1:]:print(verify_scene(game),flush=True)
    else:package()
