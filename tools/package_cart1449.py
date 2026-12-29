# SPDX-License-Identifier: MIT
"""Validate warm-map ordering and package only the tested ARM binary."""
import json
import sys
from unittest.mock import patch
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1449 import ARM,BASE,OUT,PRIOR,MODES,GAMES
from package_boards1311 import sha
from package_fps1427 import archive

GUIDE="""세이브를 백업한 뒤 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
라그랑주 포인트에서 L+R로 슬롯 1을 불러오세요. 복잡한 방에서 사다리로 작은 방에 다녀오세요.
디버그판은 실행 후 약 55초에 복잡한 방으로 돌아와 종료될 때까지 좌우로 걸어 보세요.
종료 후 1449의 frame, stop, progress, game-last 네 로그를 회차별로 보관하세요.
배포판에서도 방을 오가며 화면 흔들림과 잔상을 확인하세요. 별도 빈 슬롯에 저장한 후 이동하고 다시 불러오세요.
L+R로 메뉴를 열고 EXIT TO MENU를 선택해 SD 메뉴 복귀를 확인하세요."""

def load(path):
    return json.loads(path.read_bytes())

def regress():
    import regress_cart1446 as test
    with patch.multiple(test,ARM=ARM,BASE=BASE,OUT=OUT):
        test.main()

def package():
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    ff=load(OUT/'ff.json')
    dq=load(OUT/'dq.json')
    assert all(not ff[k]['scene']['changed_pixels'] for k in ('item','menu','boss'))
    assert [dq[k]['frames'] for k in ('north','turn')]==[6,12]
    updates={}
    checks={}
    for k,(chip,name,words) in GAMES.items():
        arm=load(ARM/f'{k}-check.json')
        assert arm['retail']['menu_released']
        saves=[load(ARM/(n+'-save.json')) for n in {'gim':['gima','gimb'],'lag':['laga'],'jbr':['jbra']}[k]]
        assert all(slot['bytes']==words*8 and list(MODES)==slot['modes'] for slot in saves)
        checks[k]=dict(id=hex(chip),menu=arm,saves=saves)
    results={}
    links={label+'-'+mode:sha((folder/mode/'link/src/obj-nes-100/sd2snes.elf').read_bytes())
           for label,folder in [('1448',BASE),('candidate',ARM)] for mode in MODES}
    for case in ('','ladder-','mixed-','reentry-','84-','b5-','equivalent-reentry-'):
        item=load(OUT/'lag-tests'/(case+ARM.name+'-comparison.json'))
        assert item['links']==links and len(item['guards'])==4
        sets=item['versions']
        summary={}
        for label,v in sets.items():
            assert v['debug']==v['release']
            rows=[]
            for i,d in enumerate(v['debug']):
                baseline=sets['1448']['debug'][i]
                assert d['pixels_cgram']==baseline['pixels_cgram'] and d['outputs']==baseline['outputs']
                warm=d['frames'][2:]
                sums={k:sum(x[k] for x in warm) for k in ('tile','seal','ea')}
                rows.append(dict(credit=d['credit'],hold=d['hold'],events=d['warm'],positions=sums))
            summary[label]=rows
        results[case.strip('-') or 'directed']=dict(source=item['source'],board=item['board'],
            units=item['units'],guards=item['guards'],data=summary)
    compare=load(OUT/'ladder/compare.json')
    assert sorted(map(len,compare.values()))==[3,7]
    assert not any(r['mismatch'] for group in compare.values() for r in group)
    from test_lag1449 import reentry
    frames=reentry()[1:]
    changed=[]
    for before,after in zip(frames,frames[1:]):
        a,b=before[0][0],after[0][0]
        assert len(a)==len(b)==33*28
        counts=[sum(a[i]!=b[i] for i in range(x,len(a),33)) for x in range(33)]
        changed.append({str(x):count for x,count in enumerate(counts) if count})
    assert changed==[{'0':28,'32':28},{}]
    assert results['reentry']['data']['candidate'][1]['events']['map_bytes']==7928
    consumer={}
    for n in ('directed','mixed','ladder','reentry'):
        for suffix in ('','_q9'):
            case=n+suffix
            holds=[22000,24000,25000,26000,27000]
            if n=='reentry':holds=[4000,*range(8000,28000,1000)]
            elif not suffix:holds=[13000,17000]+holds+[30000,33000]
            consumer[case]={'hold_us':holds}
            for version,profile in [('1448','ref'),('candidate',ARM.name)]:
                summary=[]
                for h in holds:
                    entry=load(OUT/'consumer'/case/f'{case}-{profile}_spi-{h}-16.json')
                    assert entry['elf']==links[version+'-debug']
                    summary.append(entry['summary'])
                consumer[case][version]={k:[r[k] for r in summary] for k in
                    ('vblank','after246','pre_bytes','tile_return_ms','seal_to_display_ms','from_anchor_ms')}
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for mode in MODES:
        name,h=archive(mode,updates,edition=1449,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE,prior_images=40)
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1449' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') for n in z.namelist())==40
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1449,prior=1448,files=files,images=40,changed=['firmware.stm'],
                retained=retained,routes=routes,checks=checks,ff3=ff,dq4=dq,elf=links,profile=ARM.name,
                arm=results,mesen_rtl=compare,changed_source_columns=changed,
                timing='65816 in Mesen, debug ELF, synthetic BEGIN delay, 5.25 MHz + 16 us; peer 2 or q9. Not hardware FPS.',
                consumer=consumer,physical_verified=False)
    (REPO/'analysis/nes-cart1449.json').write_text(json.dumps(report,indent=2)+'\n')
    print(files)

if __name__=='__main__':
    for key in sys.argv[1:] or ['package']:
        {'regress':regress,'package':package}[key]()
