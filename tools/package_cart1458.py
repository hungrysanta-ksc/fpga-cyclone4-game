# SPDX-License-Identifier: MIT
"""Bind ROM service, receiver, checkpoint, FatFS and programmer evidence to two SD roots."""
import json
from zipfile import ZipFile
from struct import unpack_from
from zlib import crc32

from package_fps1427 import archive
from boards1458 import PREV, REPO, OUT, DATA, NAMES, MODES, MISSING
from images1458 import FINAL, LABELS, audit, sha, select
from receiver1458 import program

GUIDE="""전원을 끈 뒤 SD 카드의 sd2snes/nesstate와 sd2snes/saves를 먼저 백업하세요.
한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요. 기존 폴더를 삭제하거나 동기화로 비우지 마세요.
1457과 비교해 firmware.stm과 NES 보드 이미지 41개가 변경됩니다. 두 판본을 섞지 마세요.

기존 파일은 이름을 바꾸지 않아도 읽습니다. 새로 저장할 때 ROM 이름과 식별값을 사용합니다.
퀵세이브   /sd2snes/nesstate/게임 이름 [식별값-크기].slot1a.nsv
일반 저장  /sd2snes/saves/nes/게임 이름 [식별값-크기].sram-a.nsv
일반 저장은 게임에서 지원하는 경우에만 생성합니다. 둘 다 확인 정보가 있는 NSV 형식입니다.
a와 b는 번갈아 쓰는 두 세대입니다. 둘 다 보관하세요. 예전 파일은 자동 삭제하지 않습니다.
1457 이하로 돌아가면 새 파일을 인식하지 못합니다. 백업을 따로 유지하세요.
PC에서 다운로드하며 (1) 등이 덧붙은 복사본은 SD 원본과 다릅니다. 원래 이름의 SD 파일을 사용하세요.

1. 고양이 닌자전 한글판의 슬롯 1을 로드하고 일시정지 중이면 START로 해제하세요.
   SCORE 002300 부근에서 제자리와 좌우 이동 중 하트, SCORE, HELP, NINPO 줄이 밀리는지 보세요.
2. 악마성 전설 한글판(Akumajou Densetsu.nes, 871fd397)의 슬롯 1을 불러오세요.
   1-02의 점수 000500이 보이는 계단에서 잠시 기다리고, 계단을 오르내리며 위쪽 상태창,
   벽돌 배경과 캐릭터의 상대 위치를 확인하세요. L+R로 메뉴를 열고 B로 닫은 뒤 다시 보세요.
3. 기존 세이브가 있는 RPG에서 빈 슬롯에 저장하고 이동한 뒤 퀵로드하세요.
   게임 내 일반 저장 후 EXIT TO MENU로 나가고 게임을 다시 실행해 일반 저장도 확인하세요.
   SD에서 위 두 경로와 파일 이름을 확인하세요. 기존 슬롯을 덮어쓸 필요는 없습니다.
4. 패미컴 점프 II, 저스트 브리드 한글판, 파판 III, 드퀘 IV 등에서 기존 슬롯 로드,
   이동 후 재로드, 메뉴 복귀와 재실행을 확인하세요. 화면이 밀리면 영상과 판본을 기록하세요."""


def read(key):
    return json.loads((OUT/key).read_bytes())


def checks():
    targets=read('targets.json')
    assert targets==json.loads((PREV/'targets.json').read_bytes())
    names=[row['file'] for items in targets['boards'].values() for row in items]
    assert all(names) and all(targets['boards'].values())
    max_size=max(len(n.encode('cp1252')) for n in names)
    assert max_size-4+len(' [00000000-100000].slot1a.nsv')<=253
    tests=dict(accepted=targets['accepted'],unsupported=targets['unsupported'],max_file_bytes=max_size)
    for mode in MODES:
        r=read(f'saves/{mode}.json')
        assert r['calls']==25 and r['power_cut'] and r['cross_layout_fallback'] and r['serial_wrap']
        assert r['minimum_live_free_bytes']>=1024 and r['max_component']==253
        lfn=read(f'saves/{mode}-names.json')
        assert lfn['guards_pass']==3 and len(lfn['menu'])==2
        sram=read(f'saves/{mode}-battery.json')
        assert sram['damaged_latest_recovered']==5 and sram['bytes']==8192
        tests[mode]=dict(bank=r,lfn=lfn,sram=sram)
        slots={**read(f'saves/{mode}-slots.json'),**read(f'saves/{mode}-archived.json')}
        slots['871fd397']=read(f'saves/{mode}-akuma.json')
        assert slots['871fd397']['previous']==4
        assert len(slots)==13 and slots['7cc9c669']['previous']==8
        assert all(row['latest']==row['previous']+1 for row in slots.values())
        kept={key:{k:v for k,v in row.items() if k!='filename'} for key,row in slots.items()}
        assert tests.setdefault('legacy',kept)==kept
    return tests


def reports():
    video=read('video/evidence.json')
    assert [video[n]['index'] for n in ('3760','3761')]==[339,259]
    for row in video.values():
        assert not (row['control']['dx'] or row['control']['dy'])
        assert row['moving']['aligned']<row['moving']['mean_error']
    receiver=read('receiver/report.json')
    display=read('receiver/repeat/report.json')
    assert receiver['profiles']==82 and receiver['programs']==9
    assert receiver['menu_cases']==54 and receiver['mixed_frames']==81
    assert len(receiver['normal_split'])==9 and max(r['latest'] for r in receiver['normal_split'])<=246
    assert {'cat','a','castle','akuma','catseq','catnmi'}<=set(display['cases'])
    assert display['totals']['frames']==28 and display['totals']['cases']==9
    for mode,d in display['firmware'].items():
        assert read('repeat/validation/matched.json')[mode]==d['sha256']
    for row in display['cases'].values():
        assert not any(row['new_ch1']) and not any(row['new_ch4'])
        assert row['negative_both']==row['old_ch1']
        assert row['program']==sha(program(row['board'],raw=True))
    scenes=read('scenes/summary.json')
    poses={s['key']:s for s in scenes['poses']}
    assert {'cat','active5','catfield','catrun1','catnmi','castle','a','b','latest','akuma'}<=set(poses)
    assert all(s['original_pixels']==57344 and len(s['equal_profiles'])==6 for s in poses.values())
    sequence=read('scenes/sequence.json')
    assert sequence['profiles']==4 and sequence['packets']==111
    assert scenes['akuma_mesen']['changed_playfield_pixels_2_349']==0
    assert scenes['akuma_mesen']['consistent_fields']==358
    assert poses['akuma']['mesen_layout_errors']['forward']==0
    final={}
    for key,ref in {**poses,'catseq':sequence}.items():
        pose=read(f'repeat/feed-{key}.json')
        assert pose['profiles']==2 and pose['pixels_cgram']==ref['pixels_cgram']
        assert pose['previous_sha256']==ref['feed_sha256'] and pose['packets']==ref['packets']
        final[key]=pose
    for name,row in display['cases'].items():
        pose=final['catrun1' if name=='catrun1b' else name]
        assert row['feed']==pose['feed_sha256'] and row['first_bound']==pose['previous_sha256']
    receiver.pop('slots')
    receiver.pop('history')
    guards=read('guard/summary.json')
    assert guards['profiles']==42 and set(guards['guard_added'])==MISSING
    spi=read('compact-test/checked.json')
    seams={}
    for key,expected in [('cat',6766),('catrun1',9273)]:
        folder=f'receiver/mn4/bank-{key}-1'
        old=read(folder+'/summary.json')
        new=read(folder+'-repeat/summary.json')
        assert old['synthetic'] and new['synthetic'] and new['aligned'] and not old.get('aligned',False)
        assert old['fit']['shift']==[-40,8] and old['fit']['count']==expected
        assert new['fit']['shift']==[0,0] and not new['fit']['count']
        assert old['tests']['00']['rgb']==new['tests']['11']['rgb']==new['tests']['10']['rgb']
        assert new['tests']['11']['program']==sha(program('mn4',raw=True))
        seams[key]={'synthetic_history':True,'stale_bg1sc':True,
                    'before':old['fit'],'after':new['fit'],'rgb':new['tests']['11']['rgb']}
    before,after=[read(f'receiver/vrc6/bank-{trial}/summary.json') for trial in ('aligned','repeat')]
    assert before['synthetic'] and after['synthetic']
    assert before['tests']['healthy']['rgb']==after['tests']['healthy']['rgb']
    assert before['fit']['shift']==[0,24] and before['fit']['count']==14867
    assert after['fit']['count']==127 and after['fit']['first']==after['fit']['last']==48
    assert after['tests']['inject']['bg1sc'][4:6]==[[48,81],[49,49]]
    for info in (before,after):
        for test in info['tests'].values():
            assert test['program']==sha(program('vrc6',raw=True))
            assert test['source']==poses['akuma']['pixels_cgram']
    seams['akuma']={'before':before,'after':after}
    capacity=read('receiver/mode-capacity.json')
    assert [c['max_bytes'] for c in capacity]==[26,36,46,56,66,76,81]
    return dict(capacity=capacity,display=display,final_feeds=final,sequence=sequence,seams=seams,video=video,scenes=scenes,
                receiver=receiver,service=guards,compact=spi,arm=checks())


def test_list(dest):
    # CRC names below are only test fixtures, not part of the firmware.
    samples=dict(axd='c50a8304',chrram='4be84aa7',m5f='cb387002',m5u='9ac62bb9',
                 m5w='bc1f179e',ms='df472057',tb='4de6a02b')
    games=read('targets.json')['boards']
    checked=set(read('saves/debug-archived.json'))|set(read('saves/debug-slots.json'))|{'871fd397'}
    rows=['NES 1458 실기 점검용 ROM 목록','',GUIDE,'',
          '복원 중 ROM 읽기 차단을 추가한 20개 보드에서 한 게임씩 골랐습니다.',
          '숫자는 파일 CRC32입니다. 같은 게임도 패치와 판본에 따라 보드가 달라질 수 있습니다.',
          '기존 파일이 있으면 슬롯 1을 먼저 확인하고, 추가 저장은 빈 슬롯을 사용하세요.','']
    tested=[]
    empty=[]
    for n in sorted(MISSING):
        found=[r for r in games[n] if r['crc32']==samples.get(n,games[n][0]['crc32'])]
        r=found[-1]
        label='nes-'+n+'.bi3   '+r['crc32']+'   '+r['folder']+'/'+r['file']
        (tested if r['crc32'] in checked else empty).append(label)
    rows+=['기존 실기 슬롯으로 이전 및 재로드를 확인한 보드']+tested
    rows+=['','새로 저장 후 확인할 보드']+empty
    rows+=['','위 목록 외에도 모든 보드에 화면 분할 보호와 공통 저장 규칙이 적용됩니다.']
    (dest/'NES-1458-TEST-ROMS.txt').write_bytes(('\n'.join(rows)+'\n').replace('\n','\r\n').encode('utf-8-sig'))


def package():
    info=reports()
    images={}
    assert len(MISSING)==20 and len(NAMES)==41
    for label in sorted(LABELS):
        dst,name,mode,eco,original,fit=select(label)
        stats,raw,blob=audit(label)
        saved=read(f'images/{label}/verified.json')
        assert all(saved[k]==v for k,v in stats.items())
        assert saved['programmer'].startswith('final repeat')
        assert saved['programmer_sha256'] and sha(raw)==saved['rbf_sha256']
        assert (dst/f'nes-{name}.bi3').read_bytes()==blob and sha(blob)==saved['image_sha256']
        assert sha((fit/'inputs/nes_rom_service.sv').read_bytes())==info['service']['source'][label]
        if saved['compact']:
            proof=info['compact']['boards'][label]
            assert proof['sha256']==sha((fit/'inputs/nes_checkpoint_spi.sv').read_bytes())
            assert proof['prior_sha256']==sha((original/'inputs/nes_checkpoint_spi.sv').read_bytes())
        images[label]=saved
    files={}
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    test_list(dest)
    for mode in MODES:
        updates={}
        for name in sorted(NAMES):
            key='chrram-debug' if mode=='debug' and name=='chrram' else name
            filename=f'nes-{name}.bi3'
            updates[filename]=(DATA/key/filename).read_bytes()
            assert sha(program(name,mode,raw=True))==images[key]['receiver_sha256']
        fn,digest=archive(mode,updates,edition=1458,previous=PREV,root=FINAL,dest=dest,
                          instructions=GUIDE,prior_images=41)
        with ZipFile(dest/fn) as z, ZipFile(PREV/'handoff'/fn.replace('1458','1457')) as old:
            assert z.testzip() is None and set(z.namelist())==set(old.namelist())
            assert not any(n.lower().endswith(('.nes','.srm','.nsv','.mp4')) for n in z.namelist())
            paths=[n for n in z.namelist() if n.startswith('sd2snes/')]
            assert json.loads(z.read('manifest.json'))['files']=={n[8:]:sha(z.read(n)) for n in paths}
            changed={n[8:] for n in paths if z.read(n)!=old.read(n)}
            assert changed==set(updates)|{'firmware.stm'}
            fw=z.read('sd2snes/firmware.stm')
            assert read('repeat/validation/matched.json')[mode]==sha(fw)
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1458' in fw)==(mode=='debug')
            for tag in [b'/sd2snes/saves/nes/',b'.slot%lu%c.nsv',b'.sram-%c.nsv']:
                assert tag in fw
            files[fn]=dict(sha256=digest,firmware_bytes=len(fw),firmware_sha256=sha(fw),
                           sd_files=len(paths),changed=len(changed))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1458,prior=1457,boards=len(NAMES),files=files,physical_verified=False,
                images=images,tests=info)
    (REPO/'analysis/nes-cart1458.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(files,flush=True)


if __name__=='__main__':
    package()
