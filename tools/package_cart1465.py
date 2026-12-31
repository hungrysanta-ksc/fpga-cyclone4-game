# SPDX-License-Identifier: MIT
"""Verify the exact fitted board inputs, timings and the archived 1464 receiver."""
import json,re
from pathlib import Path
from zipfile import ZipFile
from prepare_cart1465 import BASE,OUT,STRICT,COMPACT,client,read,sources
from package_boards1311 import timing,sha,encode,decode
from package_fps1427 import archive,FIRMWARE
from image_cart1413 import check_sram

DEST=OUT/'handoff'
GUIDE="""기존 저장을 백업한 뒤 한 판본의 sd2snes 폴더만 SD 루트에 덮어쓰세요.
반복 점멸이 포함됩니다. 빛에 민감하면 전투 진입 시험을 피하세요.
천지를 먹다 2 구판은 전투 전 필드에서, v0.91은 마을 밖에서 적과 만나세요.
짧은 암전 반복 후 화면이 어두워지고 전투 화면과 명령창이 정상 복원되는지 확인하세요.
대화창과 퀵로드, 메뉴 복귀도 확인하세요. 파판3의 흑백 전환은 유지합니다."""

def board(k,b):
    variant='compact' if k in COMPACT else 'board'
    src=OUT/k/variant
    fit=OUT/k/('fit2' if k in COMPACT else 'fit')
    info=timing(fit)
    assert info['STA_checks']==57 and info['min_slack_ns']>=0
    check_sram('active' if len((fit/'sram.tsv').read_text().splitlines())>1 else 'mxr',fit,info)
    d=fit/'inputs'
    def inventory(p):return {x.relative_to(p) for x in p.rglob('*') if x.is_file()}
    files=inventory(b)
    assert inventory(src)==inventory(d)==files
    assert read(d)==read(client(k))
    delta={}
    for f in sorted(files):
        data=(d/f).read_bytes()
        assert data==(src/f).read_bytes()
        if (b/f).read_bytes()!=data:delta[f.as_posix()]=sha(data)
    assert set(delta)-{'sink-program.hex'}=={'nes_live_joint.sv','nes_native_raster181.sv'}
    raw=(fit/'board.rbf').read_bytes()
    image=encode(raw)
    assert decode(image)==raw
    info.update(inputs=delta,variant=variant,receiver_sha256=sha(read(d)),image_sha256=sha(image))
    print(k,info['LE'],info['LAB'],info['min_slack_ns'],flush=True)
    return info,image

def evidence():
    survey=json.loads((OUT/'survey.json').read_bytes())
    assert set(sources())-{'chrram-debug'}==set(v['board'] for v in survey.values())
    assert not any('error' in v for v in survey.values())
    strict=[];partial=[];other=[]
    for k,b in sources().items():
        r=(b/'nes_native_raster181.sv').read_text()
        if 'line_mask==0' in r:strict.append(k)
        elif 'real_groups' not in (b/'nes_native_frame201.sv').read_text() or k=='jh':partial.append(k)
        else:other.append(k)
    assert set(strict)==set(STRICT)
    log=(OUT/'rtl.log').read_text()
    for k in [*STRICT,'old-m5u','old-cool']:
        assert k+' PASS' in log
        text=(OUT/f'{k}-vsim.log').read_text(errors='replace')
        assert '# Errors: 0,' in text and '# PASS blank mask=06 nonbackdrop=1 valid=0' in text
        assert '# PASS blank mask=06 nonbackdrop=0 valid='+str(int(k in STRICT)) in text
    for k in ['m5f','chrram','chrram-debug']:
        assert 'PASS grayscale '+k in log
        assert (OUT/f'gray-{k}-vsim.log').read_text(errors='replace').count('flips=31 seen=32')==2
    cadence=(OUT/'cadence-vsim.log').read_text(errors='replace')
    rounds=re.findall(r'# PASS cadence stride=(\d+) phase=(\d+) count=(\d+) edges=(\d+)',cadence)
    assert len(rounds)==10 and cadence.count('count=10 edges=9')==5
    linked=json.loads((OUT/'arm.json').read_bytes())
    assert all(v==[0,0,1,0,1,0,0,1,1,0,0] for x in linked.values() for v in x.values())
    check=(OUT/'check.log').read_text()
    for k in STRICT[:-1]:
        assert json.loads((OUT/'trial'/(k+'-check.json')).read_bytes())['retail']['menu_released']
    for mode in ['debug','release']:
        for k in ['cool','m5u','chrram']:assert 'PASS state '+mode+' '+k in check
    reference={}
    for k,n in [('old',243),('rev',7968)]:
        rows=[l.split() for l in (OUT/'encounter'/(k+'.trace')).read_text().splitlines() if not l.startswith('W ')]
        scene=[(int(m,16),int(y)) for f,m,y,p in rows if n<=int(f)<n+30]
        assert len(scene)==30 and all((m,y>0)==((30,True) if i%2 else (6,False)) for i,(m,y) in enumerate(scene))
        reference[k]=dict(first=n,frames=30,edges=29,decimated_edges=[0,0])
    return dict(edition=1465,baseline=1464,hardware_tested=False,reference=reference,
        cadence_columns=['stride','phase','captured','transitions'],cadence=[list(map(int,x)) for x in rounds],
        arm=linked,clock=json.loads((OUT/'clock.json').read_bytes()),modified=STRICT,
        existing_layer_off=sorted(other),limited=sorted(partial),scan_frames_per_game=2400,survey=survey)

def main():
    report=evidence()
    entries={k:board(k,b) for k,b in sources().items() if k in STRICT}
    report['boards']={k:i[0] for k,i in entries.items()}
    report['files']={}
    DEST.mkdir(exist_ok=True)
    for mode in ['debug','release']:
        updates={'nes-'+k+'.bi3':entries[k+'-debug' if k=='chrram' and mode=='debug' else k][1] for k in STRICT[:-1]}
        name,h=archive(mode,updates,edition=1465,previous=BASE,root=OUT/'trial',dest=DEST,
                       instructions=GUIDE,prior_images=42,reuse_release_firmware=True)
        with ZipFile(DEST/name) as z:
            assert not any(f.endswith(('.nes','.nsv','.srm')) for f in z.namelist())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')))
    (DEST/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    path=Path('analysis/nes-cart1465.json')
    path.write_text(json.dumps(report,indent=2)+'\n',newline='\n')
if __name__=='__main__':main()
