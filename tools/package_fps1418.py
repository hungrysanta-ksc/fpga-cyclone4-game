# SPDX-License-Identifier: MIT
"""Bind 1418 archives to the checked AXD driver, RTL, programmer and regression tests."""
import json
import struct
import sys
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import crc32

import image_cart1413 as images
from image_cart1413 import sha,decode
from prepare_fps1418 import OUT,ARM,LAST as PREV,TREE,NAME,OLD,RTL,REPO
from prepare_fps1414 import AXD_IDS
from package_fps1414 import passed
from play_boards1344 import GAMES
from arm_cart1413 import GAMES as COMPAT

def image():
    with patch.object(images,'OUT',OUT),patch.dict(images.TRIALS,{TREE:RTL.name}):
        images.image(TREE,RTL.name,arm=ARM)

def load(path):
    return json.loads(path.read_bytes())

def pack(mode,out,blob,proof):
    name=f'NES-1418-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(PREV/'handoff'/name.replace('1418','1417')) as src:
        files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        old=json.loads(src.read('manifest.json'))['files']
        assert old=={n:sha(d) for n,d in files.items()}
    assert len(files)==40 and sum(n.startswith('nes-') for n in files)==35
    assert files[NAME]==(OLD/NAME).read_bytes()
    files[NAME]=blob
    fw=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
    check=crc32(fw[512:])
    assert struct.unpack_from('<III',fw,8)==(len(fw)-512,check,0xffffffff^check)
    assert len(fw)<=212992 and (b'debug1418' in fw)==(mode=='debug') and b'debug1417' not in fw
    assert all(len(fw)==load(ARM/(key+'-check.json'))[mode] for key in COMPAT)
    files['firmware.stm']=fw
    hashes={n:sha(d) for n,d in files.items()}
    assert {n for n in files if hashes[n]!=old[n]}=={'firmware.stm',NAME}
    note=('게임이 시작되면 조작하지 말고 60초 후 자동으로 메뉴에 돌아올 때까지 기다려 주세요.\n'
          '세 번 반복한 뒤 debug1418가 들어간 progress, game-last, frame, stop 파일을 회차별로 함께 보관하세요.'
          if mode=='debug' else '배포판은 시간 제한이 없습니다. L+R로 메뉴를 열어 저장과 불러오기, 메뉴 복귀를 확인하세요.')
    guide=f"""NES 1418 {mode}
기존 세이브를 백업한 뒤 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
Contra (U) [!].nes 미국판을 직접 선택하세요. ROM과 세이브는 포함하지 않았습니다.
{note}
11초·38초·49초 근처의 장면 전환과 15~25초·45~60초의 이동 중에 화면 깨짐, 끊김, 소리만 나는 증상이 있는지 확인하세요.
"""
    with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,d in files.items():z.writestr('sd2snes/'+k,d)
        z.writestr('manifest.json',json.dumps(dict(edition=1418,profile=mode,files=hashes),indent=2))
        z.writestr('README-KO.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(out/name) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)+2
        assert all(z.read('sd2snes/'+n)==d for n,d in files.items())
    proof['archives'][name]=dict(sha256=sha((out/name).read_bytes()),firmware_bytes=len(fw),
        firmware_sha256=hashes['firmware.stm'],nes_images=35,unchanged_nes_images=34)
    return hashes


def verify_rtl():
    def source(folder):
        return {q.relative_to(folder/TREE).as_posix():sha(q.read_bytes()) for q in (folder/TREE).rglob('*') if q.is_file()}
    before,after=source(OLD),source(RTL)
    assert before.keys()==after.keys() and {n for n in before if before[n]!=after[n]}=={'sink-program.hex'}
    spi=load(REPO/'analysis/nes-fps1414.json')['rtl']['spi']
    for name,digest in spi['sources'].items():
        src=REPO/'tests/nes-functional'/name if name=='spi1277_tb.sv' else RTL/TREE/name
        assert sha(src.read_bytes())==digest
    from play_boards1344 import CARTS
    tests={k:passed(RTL,'boot-'+k,'1344 debug and fast boot') for k in CARTS}
    tests['profiles']=passed(RTL,'boundary','dual-clock geometry')
    for k,match in [('u1204','SAVE STOP cold LOAD'),('u3514','pin capture'),
                    ('checkpoint','2658 words each way'),('replay-1415-u1204','normal=224'),
                    ('replay-1415-u3514','normal=224')]:
        tests[k]=passed(RTL,k,match)
    tests['drive']=passed(RTL,'status','status1416')
    for phase in (1,2):
        for label,match in [('lease','axd1414'),('steady','steady1414')]:
            key=f'{label}-{phase}'
            tests[key]=passed(RTL,key,match)
    tests['blank']=passed(OUT,'blank-sync','complete backdrop')
    return dict(tests=tests,spi=spi)

def results():
    start=load(OUT/'startup.json')
    boot=load(OUT/'phase.json')
    assert len(start['old'])==len(start['sync'])==len(boot['3300'])==16
    assert all(q['ready'] in (249,250) for q in start['sync'])
    handshake=load(ARM/'handshake.json')
    assert all(handshake[f'axd-{b:02x}']['resume_at']==[65] for b in AXD_IDS)
    ev=load(OUT/'evidence.json')
    for scene in ('entry','wipe','eight','walk','late'):
        assert ev[scene+'-debug']==ev[scene+'-release']
    trials={}
    events={}
    for k in ('credit','compact','common','measured'):
        rows=load(OUT/('timed-'+k+'.json'))
        assert len(rows)==20
        trials[k]={name.replace('-'+k+'-','-'):sum(r['vb'] for r in frames) for name,frames in rows.items()}
        if k in ('credit','measured'):
            events[k]={name.split('-')[0]:v for name,v in rows.items() if name.endswith('-9000-8')}
    assert trials['measured']==trials['common']
    for name,v in trials['measured'].items():
        assert v<=trials['credit'][name]
    for key in ('entry','wipe'):
        assert [q['vb'] for q in events['measured'][key]]==[2]*7
    return dict(queue_ready=start,boot=boot,handshake=handshake,trial_intervals=trials,
                samples_9ms_8us=events,checks=ev,
                scope='Linked ARM transaction traces, Mesen 65816. Conditional ingress and SPI gaps, placeholder tile contents. Not a full board measurement.')

def package():
    from package_boards1320 import paths
    import check_cart_stage1057 as stage
    checked=load(RTL/'verified.json')
    blob=(RTL/NAME).read_bytes()
    assert sha(blob)==checked['image_sha256'] and decode(blob)==(RTL/'fit/board.rbf').read_bytes()
    assert checked['STA_checks']==57 and checked['min_slack_ns']>=0
    now=paths(RTL/'fit')
    prior=paths(OLD/'fit')
    assert now==prior
    assert now['Unconstrained Clocks']==now['Illegal Clocks']==[0,0]
    def pins(folder):
        rows=(folder/'fit/board.sta.rpt').read_text(errors='replace').splitlines()
        groups=[]
        for i,line in enumerate(rows):
            if line.count(';')==2 and line.split(';')[1].strip() in ('Unconstrained Input Ports','Unconstrained Output Ports'):
                j=i+4
                names=[]
                while rows[j].startswith(';'):
                    names.append(rows[j].split(';')[1].strip())
                    j+=1
                groups.append(sorted(names))
        assert list(map(len,groups))==[62,59,62,78]
        return groups
    assert pins(RTL)==pins(OLD)
    with patch.object(stage,'OUT',ARM):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    proof=dict(edition=1418,hardware_reference=1416,package_base=1417,measured_fps=None,
               fit=checked,same_unconstrained_ports=True,unconstrained_setup_hold=now,release_timer_and_reset=True,
               rtl=verify_rtl(),measurements=results(),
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
    (REPO/'analysis/nes-fps1418.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('PASS 1418',proof['archives'])

if __name__=='__main__':
    if sys.argv[1:]==['image']:image()
    else:package()
