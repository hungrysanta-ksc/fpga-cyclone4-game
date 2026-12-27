# SPDX-License-Identifier: MIT
"""Bind 1417 archives to the checked AXD driver, RTL, programmer and regression tests."""
import json
import struct
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import crc32

from image_cart1413 import sha,decode
from prepare_fps1417 import OUT,ARM,LAST as PREV,TREE,NAME,RTL,REPO
from prepare_fps1414 import AXD_IDS
from package_fps1414 import passed
from play_boards1344 import GAMES
from arm_cart1413 import GAMES as COMPAT

def load(path):
    return json.loads(path.read_bytes())

def pack(mode,out,blob,proof):
    name=f'NES-1417-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(PREV/'handoff'/name.replace('1417','1416')) as src:
        files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        old=json.loads(src.read('manifest.json'))['files']
        assert old=={n:sha(d) for n,d in files.items()}
    assert len(files)==40 and sum(n.startswith('nes-') for n in files)==35
    assert files[NAME]==(RTL/NAME).read_bytes()
    files[NAME]=blob
    fw=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
    check=crc32(fw[512:])
    assert struct.unpack_from('<III',fw,8)==(len(fw)-512,check,0xffffffff^check)
    assert len(fw)<=212992 and (b'debug1417' in fw)==(mode=='debug') and b'debug1416' not in fw
    assert all(len(fw)==load(ARM/(key+'-check.json'))[mode] for key in COMPAT)
    files['firmware.stm']=fw
    hashes={n:sha(d) for n,d in files.items()}
    assert {n for n in files if hashes[n]!=old[n]}=={'firmware.stm'}
    note=('게임이 시작되면 조작하지 말고 60초 후 자동으로 메뉴에 돌아올 때까지 기다려 주세요.\n'
          '세 번 반복한 뒤 debug1417가 들어간 progress, game-last, frame, stop 파일을 회차별로 함께 보관하세요.'
          if mode=='debug' else '배포판은 시간 제한이 없습니다. L+R로 메뉴를 열어 저장과 불러오기, 메뉴 복귀를 확인하세요.')
    guide=f"""NES 1417 {mode}
기존 세이브를 백업한 뒤 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
Contra (U) [!].nes 미국판을 직접 선택하세요. ROM과 세이브는 포함하지 않았습니다.
{note}
11초·38초·49초 근처의 장면 전환과 15~25초·45~60초의 이동 중에 화면 깨짐, 끊김, 소리만 나는 증상이 있는지 확인하세요.
"""
    with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,d in files.items():z.writestr('sd2snes/'+k,d)
        z.writestr('manifest.json',json.dumps(dict(edition=1417,profile=mode,files=hashes),indent=2))
        z.writestr('README-KO.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(out/name) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)+2
        assert all(z.read('sd2snes/'+n)==d for n,d in files.items())
    proof['archives'][name]=dict(sha256=sha((out/name).read_bytes()),firmware_bytes=len(fw),
        firmware_sha256=hashes['firmware.stm'],nes_images=35,unchanged_nes_images=35)
    return hashes


def results():
    def get(op,k):return load(OUT/f'{op}-{k}.json')
    data=get('pins,pixels,guards,resume',ARM.name)
    assert all(data['guards-'+ARM.name].values())
    assert all('PASS primary u'+str(n) in (OUT/'capture.log').read_text() for n in (668,2990,2998))
    for k in ['credit','seventeen',ARM.name]:
        data[k]=get('receipts',k)['receipts-'+k]
    for scene in ('walk','late'):
        assert data['credit'][scene+'-2'][1]['blocks']==7
        assert data['seventeen'][scene+'-2'][1]['blocks']==17
    def table(op,k):return {key.replace('-'+k,''):v for key,v in get(op,k).items()}
    def cadence(k):return {s:[(r['vb'],r['dma']) for r in rows] for s,rows in table('cpu',k).items()}
    assert cadence('credit')==cadence('seventeen')
    data['max_ack_delta_ms']=round(max(abs(x['ack_ms']-y['ack_ms'])
        for case,rows in table('cpu','credit').items()
        for x,y in zip(rows,table('cpu','seventeen')[case],strict=True)),4)
    assert data['max_ack_delta_ms']<0.1
    assert table('trace','credit')==table('trace','seventeen')
    data['wire']={}
    data['replay']={}
    for k in ('credit','seventeen','page','short',ARM.name):
        data['wire'][k]=table('trace',k)
        replay=data['replay'][k]={}
        for key,rows in table('cpu',k).items():
            events=(OUT/'cpu'/(key.replace('-',f'-{k}-'))/'events').read_text().splitlines()
            q=[line.split() for line in events]
            acks=[int(e[1]) for e in q if e[0]=='final']
            assert len(acks)==len(rows)+2
            report=[]
            for r,start,stop in zip(rows,acks[1:-1],acks[2:],strict=True):
                part=[e for e in q if start<int(e[1])<=stop]
                transfers=[(int(e[1]),int(e[3]),int(e[4])) for e in part if e[0]=='dma']
                seal=next(int(e[1]) for e in part if e[0]=='head' and e[4]=='3')
                last=next(int(e[1]) for e in reversed(part) if e[0]=='retire' and e[4]=='7')
                assert sum(b for _,_,b in transfers)==r['dma']
                report.append(dict(vb=r['vb'],ack_ms=r['ack_ms'],ack_line=r['line'],
                   last_tile_retire_ms=round((last-start)/21477.27,4),
                   seal_to_ack_ms=r['seal_ms'],tile_head_clocks=r['clocks']['tile'],
                   vram_bytes=sum(b for _,port,b in transfers if port==24),
                   residual_ppu_bytes=sum(b for stamp,port,b in transfers if stamp>=seal and port!=128)))
            replay[key]=report
    for key,old in data['replay']['credit'].items():
        new=data['replay'][ARM.name][key]
        assert sum(q['vb'] for q in new)<=sum(q['vb'] for q in old)
    return data

def package():
    from package_boards1320 import paths
    import check_cart_stage1057 as stage
    checked=load(RTL/'verified.json')
    blob=(RTL/NAME).read_bytes()
    assert sha(blob)==checked['image_sha256'] and decode(blob)==(RTL/'fit/board.rbf').read_bytes()
    assert checked['STA_checks']==57 and checked['min_slack_ns']>=0
    now=paths(RTL/'fit')
    assert now==load(REPO/'analysis/nes-fps1416.json')['unconstrained_setup_hold']
    with patch.object(stage,'OUT',ARM):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    proof=dict(edition=1417,hardware_reference=1416,package_base=1416,measured_fps=None,
               fit=checked,same_unconstrained_ports=True,unconstrained_setup_hold=now,release_timer_and_reset=True,
               reused_fpga=1416,measurements=results(),
               arm={},routes={},archives={})
    for k in GAMES:
        r=load(OUT/f'checked-{k}.json')
        assert r['menu'] and r['both_profiles']
        proof['arm'][k]=r
    assert set(r['board'] for r in proof['arm'].values())==set(AXD_IDS)
    assert load(OUT/'checked-routes.json')==dict(nes8=7,recent=6)
    proof['compat']={}
    for k in COMPAT:
        r=load(ARM/f'{k}-check.json')['retail']
        assert r['menu_released'] and r['sd_writes']==0
        proof['compat'][k]=r['stage_blocks']
    speeds=load(OUT/'checked-debug.json')
    assert speeds==load(OUT/'checked-release.json')
    proof['spi_hz']={k:v for k,v in speeds['hz'].items() if int(k,16) in AXD_IDS}
    proof['spi_commands']=speeds['ops']
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        r=load(ARM/f'{mode}-routes.json')
        assert r['accepted']==114 and not r['changed'] and r['negative_headers']==39
        proof['routes'][mode]=r
        hashes=pack(mode,out,blob,proof)
        if mode=='debug':debug=hashes
        else:assert {k for k in hashes if hashes[k]!=debug[k]}=={'firmware.stm','nes-chrram.bi3'}
    (out/'SHA256.txt').write_text(''.join(d['sha256']+'  '+name+'\n' for name,d in proof['archives'].items()))
    (REPO/'analysis/nes-fps1417.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('PASS 1417',proof['archives'])

if __name__=='__main__':
    package()
