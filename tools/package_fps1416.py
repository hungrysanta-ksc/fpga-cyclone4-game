# SPDX-License-Identifier: MIT
"""Bind 1416 archives to the checked AXD driver, RTL, programmer and regression tests."""
import json
import struct
import sys
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import crc32

import image_cart1413 as images
from image_cart1413 import sha,decode
from prepare_fps1416 import OUT,ARM,LAST as PREV,TREE,NAME,OLD,RTL as BOARD,FINAL as RTL,REPO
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
    name=f'NES-1416-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(PREV/'handoff'/name.replace('1416','1415')) as src:
        files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        old=json.loads(src.read('manifest.json'))['files']
        assert old=={n:sha(d) for n,d in files.items()}
    assert len(files)==40 and sum(n.startswith('nes-') for n in files)==35
    assert files[NAME]==(OLD/NAME).read_bytes()
    files[NAME]=blob
    fw=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
    check=crc32(fw[512:])
    assert struct.unpack_from('<III',fw,8)==(len(fw)-512,check,0xffffffff^check)
    assert len(fw)<=212992 and (b'debug1416' in fw)==(mode=='debug') and b'debug1415' not in fw
    assert all(len(fw)==load(ARM/(key+'-check.json'))[mode] for key in COMPAT)
    files['firmware.stm']=fw
    hashes={n:sha(d) for n,d in files.items()}
    assert {n for n in files if hashes[n]!=old[n]}=={'firmware.stm',NAME}
    note=('게임이 시작되면 조작하지 말고 60초 후 자동으로 메뉴에 돌아올 때까지 기다려 주세요.\n'
          '세 번 반복한 뒤 debug1416가 들어간 progress, game-last, frame, stop 파일을 회차별로 함께 보관하세요.'
          if mode=='debug' else '배포판은 시간 제한이 없습니다. L+R로 메뉴를 열어 저장과 불러오기, 메뉴 복귀를 확인하세요.')
    guide=f"""NES 1416 {mode}
기존 세이브를 백업한 뒤 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
Contra (U) [!].nes 미국판을 직접 선택하세요. ROM과 세이브는 포함하지 않았습니다.
{note}
11초·38초·49초 근처의 장면 전환과 15~25초·45~60초의 이동 중에 화면 깨짐, 끊김, 소리만 나는 증상이 있는지 확인하세요.
"""
    with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,d in files.items():z.writestr('sd2snes/'+k,d)
        z.writestr('manifest.json',json.dumps(dict(edition=1416,profile=mode,files=hashes),indent=2))
        z.writestr('README-KO.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(out/name) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)+2
        assert all(z.read('sd2snes/'+n)==d for n,d in files.items())
    proof['archives'][name]=dict(sha256=sha((out/name).read_bytes()),firmware_bytes=len(fw),
        firmware_sha256=hashes['firmware.stm'],nes_images=35,unchanged_nes_images=34)
    return hashes


def verify_rtl(root):
    changed={'fxpak_nes_screen137_top.sv','nes_screen_status151.sv','cdc576.sdc','initial576.sdc'}
    def source(folder):
        return {q.relative_to(folder/TREE).as_posix():sha(q.read_bytes()) for q in (folder/TREE).rglob('*') if q.is_file()}
    before,after=source(root),source(RTL)
    assert before.keys()==after.keys() and {n for n in before if before[n]!=after[n]}==changed
    for k in ('u3514','u1204','checkpoint','lease-1','steady-1'):
        assert all(n.encode() not in (root/(k+'-vlog.log')).read_bytes() for n in changed)
    priors=load(REPO/'analysis/nes-fps1414.json')
    spi=priors['rtl']['spi']
    for name,digest in spi['sources'].items():
        src=REPO/'tests/nes-functional'/name if name=='spi1277_tb.sv' else RTL/TREE/name
        assert sha(src.read_bytes())==digest
    for name in ('nes_capture_lease201.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','sink-program.hex'):
        assert (OLD/TREE/name).read_bytes()==(RTL/TREE/name).read_bytes()
    from play_boards1344 import CARTS
    tests={k:passed(RTL,'boot-'+k,'1344 debug and fast boot') for k in CARTS}
    tests['profiles']=passed(RTL,'boundary','dual-clock geometry')
    for k,match in [('u1204','SAVE STOP cold LOAD'),('u3514','pin capture'),
                    ('checkpoint','2658 words each way'),('replay-1415-u1204','normal=224'),
                    ('replay-1415-u3514','normal=224')]:
        tests[k]=passed(root,k,match)
    tests['drive']=passed(RTL,'status','status1416')
    for phase in (1,2):
        for label,match in [('lease','axd1414'),('steady','steady1414')]:
            key=f'{label}-{phase}'
            tests[key]=passed(root,key,match)
    offers={}
    for b in (OLD,RTL):
        key='blank-'+b.name
        tests[key]=passed(OUT,key,'complete backdrop')
        offers[key]=[x[2:] for x in (OUT/(key+'-vsim.log')).read_text(errors='replace').splitlines()
                     if x.startswith(('# DROP ','# OFFER '))]
    return dict(tests=tests,first_blocks=offers,unchanged_spi_phases=len(spi['phases']))

def results():
    import metrics_fps1414 as m
    from pathlib import Path
    from prepare_fps1416 import BASE
    windows=((10,15),(15,25),(35,40),(45,50),(55,60))
    with patch.object(m,'WINDOWS',windows):
        baseline=[m.read(Path.home()/'Downloads',1415,i)['windows'] for i in range(3)]
    def get(name):return load(OUT/f'data-{name}.json')
    data={k:get(k) for k in ['guards-credit','resume-credit','pixels-credit','receipts-scroll','receipts-credit']}
    assert all(data['guards-credit'].values())
    data['reference_windows']=baseline
    data['transitions']=load(OUT/'transitions.json')
    assert sum(v['writes']>0 for v in data['transitions'].values())==25
    assert all(v['colors']==1 for v in data['transitions'].values() if v['writes'])
    data['cpu']={}
    for scene in ('walk','late','wrap','closed'):
        for v in (BASE.name,'credit','pace','warm'):
            key=f'{scene}-{v}'
            data[key]=get(key)
            data['cpu'][key]={str(j):get(f'{key}-{j}') for j in range(5000,22000,4000)}
        assert data['cpu'][scene+'-credit']==data['cpu'][scene+'-scroll']
    return data

def package():
    from package_boards1320 import paths
    import check_cart_stage1057 as stage
    checked=load(RTL/'verified.json')
    blob=(RTL/NAME).read_bytes()
    assert sha(blob)==checked['image_sha256'] and decode(blob)==(RTL/'fit/board.rbf').read_bytes()
    assert checked['STA_checks']==57 and checked['min_slack_ns']>=0
    now=paths(RTL/'fit')
    prior=paths(OLD/'fit')
    # The pipelined loader has one fewer unconstrained output hold path.
    # Check the actual setup and hold pin identities as well as totals.
    assert prior['Unconstrained Output Port Paths']==[2887,3052]
    assert now=={**prior,'Unconstrained Output Port Paths':[2887,3051]}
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
    root=BOARD
    proof=dict(edition=1416,hardware_reference=1415,package_base=1415,measured_fps=None,
               fit=checked,same_unconstrained_ports=True,unconstrained_setup_hold=now,release_timer_and_reset=True,
               rtl=verify_rtl(root),measurements=results(),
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
    (REPO/'analysis/nes-fps1416.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('PASS 1416',proof['archives'])

if __name__=='__main__':
    if sys.argv[1:]==['image']:image()
    else:package()
