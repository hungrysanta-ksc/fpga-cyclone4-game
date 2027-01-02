# SPDX-License-Identifier: MIT
"""Bind the startup test to shipped boards, including all unchanged images."""
from boot_fps1481 import BASE,OUT,KEYS,TRIAL
from board_fps1475 import inherited
from board_fps1471 import REPO
from package_fps1470 import inputs,timing,encode,decode,check_sram,archive,read,sha
from zipfile import ZipFile
import json,re

GUIDE="""기존 sd2snes와 저장 파일을 백업하고 이 디버그판의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
1480 배포판은 변경되지 않았습니다. 1480 디버그판의 MN4, M36과 혼용하지 마세요.
미국 원본에서 첫 화면과 L+R 메뉴가 표시되는지 먼저 확인하세요.
1·2회는 The Manhattan Project (USA) 슬롯 1, 3·4회는 Turtle Power Edition (U) 슬롯 1입니다.
각각 무입력 한 번과 오른쪽 이동·공격 한 번으로 비교하세요. 5회는 한글판 슬롯 3에서 이동·공격하세요.
마지막 퀵로드부터 60초 후 자동 종료됩니다. 회차별 debug1481 로그 4개를 보관하세요.
다시 멈추면 반복할 필요 없이 남은 progress 로그와 해당 게임을 알려주세요."""

def source(k):
    if k in (*KEYS,'v47'):return BASE/k/'debugFit/inputs'
    if k=='cs1':return BASE/k/'fit/inputs'
    if k=='chrram':return BASE.parent/'nes-window1467/chrram-debug/fit/inputs'
    return inherited(k)

def status(src):
    s=(src/'nes_screen_status151.sv').read_text()
    assert 'reg [55:0] snapshot;' in s
    layout=re.findall(r"snapshot<=incoming.*?: \{8'he6,stage,status_error,(?:drive_sync\[1\]|observed_drive),active_sync\[1\],(.+?),8'd3\}",s)
    assert len(layout)==1
    return {"!write_n,!romsel_n,!read_n,flags,frames":56,"6'd0,16'd0":56,"3'd0,6'd0,16'd0":59}[layout[0]]

def build():
    root=OUT/TRIAL
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    suite=read(root/'debug-checks.json')
    assert len(suite)==76 and suite==read(BASE/'edge/debug-checks.json')
    tests=read(OUT/'startup.json')
    images={}
    boards={}
    with ZipFile(BASE/'handoff/NES-1480-DEBUG-SD-ROOT.zip') as old:
        widths={}
        for k in sorted(set(read(root/'selectors.json').values())):
            src=source(k)
            assert decode(old.read('sd2snes/nes-'+k+'.bi3'))==(src.parent/'board.rbf').read_bytes()
            widths[k]=status(src)
        assert len(widths)==42 and {k for k,v in widths.items() if v!=56}==set(KEYS)
    for k in KEYS:
        fit=OUT/k/'debugFit'
        src=fit/'inputs'
        old=inputs(source(k))
        new=inputs(src)
        assert new==inputs(OUT/'debug'/k) and old.keys()==new.keys()
        assert [n for n in old if old[n]!=new[n]]==['nes_screen_status151.sv']
        assert status(src)==56
        assert not tests['1480-'+k]['ready'] and tests['1481-'+k]['ready']
        t=timing(fit)
        assert t['min_slack_ns']>=0 and t['STA_checks']==57
        check_sram('v26',fit,t)
        raw=(fit/'board.rbf').read_bytes()
        blob=encode(raw)
        assert decode(blob)==raw and len(blob)<=1048576
        images['nes-'+k+'.bi3']=blob
        frames=read(OUT/f'{TRIAL}-{k}-debug.json')
        assert frames==read(BASE/f'edge-{k}-debug.json')
        boards[k]=dict(timing=t,sha256=sha(blob),bits=status(src),matched_frames=frames['frames'])
    name,digest=archive('debug',images,edition=1481,previous=BASE,root=root,dest=dest,instructions=GUIDE,prior_images=42)
    with ZipFile(dest/name) as z:
        assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
        fw=z.read('sd2snes/firmware.stm')
        assert b'NES-1480' not in fw and b'debug1480' not in fw
    report=dict(edition=1481,profile='debug',previous_widths=widths,startup=tests,boards=boards,
                arm_configs=len(suite),firmware_bytes=len(fw),name=name,sha256=digest)
    (dest/'SHA256.txt').write_text(digest+'  '+name+'\n')
    (REPO/'analysis/nes-fps1481.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')

if __name__=='__main__':build()
