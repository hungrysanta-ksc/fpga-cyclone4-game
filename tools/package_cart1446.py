# SPDX-License-Identifier: MIT
"""Validate the three independent expansions and package the SD root."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1446 import ARM,OUT,PRIOR,MODES,GAMES,PREV
import verify_lag1446
from image_cart1413 import check_sram
import image_nes_slots1300 as pgm
from package_boards1311 import sha,encode,decode,timing
from package_fps1427 import archive

GUIDE="""기존 세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
이전보다 출력이 큽니다. 처음에는 본체 음량을 낮추세요.
기믹 일본판의 오프닝 글자와 슬롯 1 로드 후 움직이지 않은 첫 스테이지 하단을 살펴보세요.
라그랑주 포인트의 오프닝과 마을 대화창을 확인하고 L+R을 눌러 잠시 기다린 뒤 B로 복귀하세요.
저스트 브리드는 배포판에서 슬롯 1 로드 후 대사를 넘기고 위쪽으로 이동하다 막힐 때 좌우를 반복하세요.
같은 문제가 발생하면 디버그판으로 재현해 종료 로그 네 개를 보내주세요.
세 게임에서 기존 슬롯과 별도의 빈 슬롯에 저장하고 로드, SD 메뉴 복귀도 확인하세요."""

def route(k):
    return OUT/k/('fit2' if k=='gim' else 'fit')

def image(k):
    root=OUT/k
    fit=route(k)
    if k=='lag':
        info=verify_lag1446.verify()
    else:
        def files(b):
            return {f.relative_to(b).as_posix():sha(f.read_bytes()) for f in b.rglob('*') if f.is_file()}
        current=files(root/k)
        assert current==files(fit/'inputs')
        prior=files(PREV[k])
        assert current.keys()==prior.keys()
        changed=sorted(n for n in current if current[n]!=prior[n])
        assert changed==['nes_dac162.sv']+(['rtl/nes.v'] if k=='jbr' else []),changed
        info=timing(fit)
        if k=='jbr':
            report=(fit/'board.map.rpt').read_text(errors='replace')
            for pin in ('RAM_WE','RAM_OE'):
                assert f'Pin "{pin}" is stuck at VCC' in report
            info.update(external_sram='OE and WE tied high')
        else:check_sram('v26',fit,info)
        info.update(inputs_checked=len(current),modified=changed)
    raw=(fit/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    with TemporaryDirectory(prefix='nes1446-') as tmp, patch.object(pgm,'LINK',ARM.resolve()), patch.object(sys,'argv',[]):
        work=Path(tmp)
        (work/'board.rbf').write_bytes(raw)
        (work/'nes-m4b.bi3').write_bytes(blob)
        pgm.check(work)
        proof=json.loads((work/'programmer/result.json').read_text())
        assert proof['passed'] and proof['image_sha256']==sha(blob) and proof['rbf_sha256']==sha(raw)
    info.update(rbf_sha256=sha(raw),image_sha256=sha(blob),image_bytes=len(blob),
                programmer_sha256=proof['programmer_sha256'])
    (OUT/f'nes-{k}.bi3').write_bytes(blob)
    (OUT/f'{k}-fit.json').write_text(json.dumps(info,indent=2)+'\n')
    print('PASS',k,len(blob),info['min_slack_ns'],flush=True)

def load(path):
    return json.loads(path.read_bytes())

def evidence(path,marker):
    log=(OUT/path).read_text(errors='replace')
    assert marker in log and '# Errors: 0,' in log,path

def compare():
    from intro1446 import compare as colors
    result={}
    for name in ('gim','gimb','gim360','lag','lag1260','lag6900','jbr','jbra','jbrwalk'):
        d=load(OUT/(name+'-plan.json'))
        assert d['1445']['sha']==d['1446']['sha']
        c=dict(pixels_cgram=d['1446']['sha'])
        for version,r in d.items():
            c[version]=dict(scroll_runs=len(r['scroll']['runs']),
                            worst_pixels=max([0]+[m['pixels'] for m in r['missed']]),
                            worst_lines=max([0]+[m['lines'] for m in r['missed']]))
        if len(name)>3:
            k=name[:3]
            evidence(f'captures/{name}/{k}-vsim.log','PASS pin capture')
            evidence(f'captures/{name}/replay-1445-{k}-vsim.log','owned=1 valid=1 errors=0000000 patcherr=00 rows=224')
        if name in ('gim360','lag1260','lag6900'):
            c['mesen_color_class_errors']=colors(name)
            assert not c['mesen_color_class_errors']
        if name in ('gim','gim360','gimb','lag1260','lag6900'):
            assert c['1446']['worst_lines']<c['1445']['worst_lines']
            assert c['1446']['worst_lines']<=(1 if name.startswith('lag') else 0)
        result[name]=c
    return result

def package():
    for i in (0,1):
        evidence(f'jbr/timing/delay{i}-vsim.log',f'PASS JBR prior={i} prefetch+CHR+PRG service=1..7')
    evidence('gim/tones-vsim.log','1536-cycle restore')
    evidence('jbr/pulse-vsim.log','restore 2048')
    evidence('lag/level-vsim.log','PASS FM 1445/1446 DAC, menu pause/resume and APU')
    evidence('lag/synth-vsim.log','restore 256 samples')
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    ff=load(OUT/'ff.json')
    dq=load(OUT/'dq.json')
    assert all(not ff[k]['scene']['changed_pixels'] for k in ('item','menu','boss'))
    assert [dq[k]['frames'] for k in ('north','turn')]==[6,12]
    displays=compare()
    updates={}
    checks={}
    for k,(chip,name,words) in GAMES.items():
        f=f'nes-{name}.bi3'
        updates[f]=(OUT/f).read_bytes()
        fit=load(OUT/f'{k}-fit.json')
        assert sha(updates[f])==fit['image_sha256']
        assert sha((route(k)/'board.rbf').read_bytes())==fit['rbf_sha256']
        assert fit['STA_checks']==57 and fit['min_slack_ns']>=0
        arm=load(ARM/f'{k}-check.json')
        assert arm['retail']['menu_released']
        saves=[load(ARM/(n+'-save.json')) for n in {'gim':['gima','gimb'],'lag':['lag'],'jbr':['jbra']}[k]]
        assert all(slot['bytes']==words*8 and list(MODES)==slot['modes'] for slot in saves)
        gain=load(OUT/k/'gain.json')
        if k!='lag':assert gain['1446']==2*gain['1445']>0
        else:assert gain==fit['synthetic_dac_spans']
        checks[k]=dict(id=hex(chip),board=fit,menu=arm,saves=saves,synthetic_dac_spans=gain)
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for mode in MODES:
        name,h=archive(mode,updates,edition=1446,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE,prior_images=40)
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1446' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') for n in z.namelist())==40
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1446,prior=1445,files=files,images=40,retained=retained,routes=routes,
                checks=checks,displays=displays,ff3=ff,dq4=dq,
                stress='One missed scroll write per trial. Directed ROM overlap, 1..7 clocks per response.',
                jbr_real_stop_cause_confirmed=False,physical_verified=False)
    (REPO/'analysis/nes-cart1446.json').write_text(json.dumps(report,indent=2)+'\n')
    print(files)

if __name__=='__main__':
    for k in sys.argv[1:] or ['package']:
        if k=='package':package()
        else:image(k)
