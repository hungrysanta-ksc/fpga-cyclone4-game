# SPDX-License-Identifier: MIT
"""Validate 1463 evidence before replacing only the ARM image in 1462 archives."""
import json
import re
import struct
from zipfile import ZipFile, ZIP_DEFLATED
from zlib import crc32
from pathlib import Path
from package_fps1427 import archive, FIRMWARE
from package_boards1311 import sha
from spi_fps1463 import OUT, ARM, BASE, LONG, boards, groups, PARTS

DEST=OUT/'handoff'
GUIDE="""세이브를 백업하고 한 판본의 sd2snes 폴더만 SD 루트에 덮어쓰세요.
실행 중 화면 전송 9종은 5.25 MHz입니다. ROM 적재와 저장 명령은 변경하지 않았습니다.
필드 이동과 전투, 물건 메뉴 열기·닫기, 빈 슬롯 저장과 로드, L+R 메뉴 복귀를 확인하세요."""

def read(name):
    return json.loads((OUT/(name+'.json')).read_bytes())

def clock_tree(b):
    pll=(b/'nes_clock_pll123.v').read_text()
    for var,val in [('clk0_divide_by',2),('clk0_multiply_by',21),('inclk0_input_frequency',125000)]:
        assert re.search(rf'{var}\s*=\s*{val}\b',pll)
    def port(file,unit,link):
        text=(b/(file+'.sv')).read_text()
        match=re.search(r'\b'+unit+r'\s+(?:#\(.*?\)\s*)?\w+\s*\((.*?)\);',text,re.S)
        assert match and link in re.sub(r'\s+','',match[1]),(b,unit)
    joint='nes_live_joint'
    port(joint,'nes_clock_pll123','.c0(ext_host_clk)')
    live=re.sub(r'\s+','',(b/(joint+'.sv')).read_text())
    assert 'host_clk=ext_host_clk' in live and 'assignout_host_clk=ext_host_clk;' in live
    port(joint,'nes_native_spi165','.clk(host_clk)')
    port(joint,'nes_direct206','.host_clk(host_clk)')
    port('nes_direct206','nes_plan_spi200','.clk(host_clk)')
    top='fxpak_nes_screen137_top'
    port(top,joint,'.out_host_clk(host_clk)')
    port(top,'nes_sink_bridge165','.clk(host_clk)')
    port('nes_sink_bridge165','nes_sink_spi165','.clk(clk)')

def evidence():
    trees=boards()
    iso=read('isolation')
    assert len(trees)==43 and iso['files'].keys()==trees.keys()
    for key,b in trees.items():
        clock_tree(b)
        assert len(iso['files'][key])==6
        for name,h in iso['files'][key].items():
            assert sha((b/(name+'.sv')).read_bytes())==h
    del iso['files']
    phase=[[i,190476 if i<8 else 95238] for i in range(16)]
    families=[]
    for sig,keys in groups().items():
        k=keys[0]
        if k=='mxr':
            for i in range(4):
                log=(OUT/k/f'mxr{i}-vsim.log').read_text(errors='replace')
                assert '# Errors: 0,' in log
                assert [[int(a),int(t)] for a,t in re.findall(r'^# PASS phase=(\d+) half_ps=(\d+)',log,re.M)]==phase
        else:
            row=read(k+'/spi1414/result')
            assert tuple(row['sources'][part+'.sv'] for part in PARTS)==sig and row['phases']==phase
        families.append(dict(keys=keys,sha256=dict(zip(PARTS,sig)),samples=64 if k=='mxr' else 16))
    assert len(families)==8
    rates={}
    for label in ['base-debug','base-release','trial-debug','trial-release','long-debug','control-debug']:
        result=read('rates-'+label)
        expect=(11,23) if label.startswith('base') else (41,75) if label.startswith('control') else (42,76)
        assert (len(result['boards']),len(result['fast']))==expect and result['commands']==1624
        rates[label]=result['fast']
    assert rates['base-debug']==rates['base-release']
    assert rates['trial-debug']==rates['trial-release']==rates['long-debug']
    assert rates['control-debug']|{'87':'191'}==rates['long-debug']
    extra=sorted(set(rates['trial-debug'].values())-set(rates['base-debug'].values()))
    assert len(extra)==31
    clocks=read('clock')
    assert len(clocks)==9 and sum(720000 in r['accepted_ticks'] for r in clocks)==3
    sel=read('selection')
    assert sel['boards']==42 and sel['profiles']==6
    state=(OUT/'state.log').read_text()
    assert state.count('Mother SRAM b')==4 and state.count('state 1890')==4
    mother=(OUT/'mother.log').read_text().splitlines()
    assert len(mother)==2 and 'sampled=256 grants=256 max_hold=10' in mother[0] and 'PASS 1458' in mother[1]
    return dict(edition=1463,selection=sel,added=extra,families=families,isolation=iso,
                commands_per_elf=1624,clock_injection=clocks,mother=mother,
                field_return_reproduced=False,physical_spi_verified=False)

def package():
    report=evidence()
    DEST.mkdir(exist_ok=True)
    hashes={}
    sizes={}
    for mode in ['debug','release','long-debug','control-debug']:
        root={'long-debug':LONG,'control-debug':OUT/'control'}.get(mode,ARM)
        fw=(root/mode.split('-')[-1]/FIRMWARE).read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        sizes[mode]=len(fw)
        if root==ARM:
            name,_=archive(mode,{},edition=1463,previous=BASE,root=root,dest=DEST,instructions=GUIDE,prior_images=42)
        else:
            name=f'NES-1463-{mode.upper()}-SD-ROOT.zip'
            speed='2625' if root!=LONG else '5250'
            assert b'debug1463' in fw and ('m191='+speed).encode() in fw
            note=f"""NES 1463 {mode}
마더 한글판 191 보드만 시간 제한이 없습니다. 이 보드의 화면 전송 속도는 {speed} kHz입니다.
다른 보드는 60초 제한, 화면 전송은 5250 kHz입니다.
세이브를 백업하고 이 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
마더 필드에서 이동, 물건 메뉴 조작, 전투를 반복하세요. 수동 종료는 L+R → EXIT TO MENU입니다.
SD 목록으로 돌아오면 debug1463 이름의 game-last, stop, progress, frame 파일을 같은 번호로 보관하세요.
60초 이후의 구간 통계는 마지막 구간에 합쳐집니다. 전체 시간은 game-last의 ticks를 100으로 나누세요.
"""
            with ZipFile(DEST/'NES-1463-DEBUG-SD-ROOT.zip') as src, ZipFile(DEST/name,'w',ZIP_DEFLATED,compresslevel=9) as dst:
                manifest=json.loads(src.read('manifest.json'))
                manifest['profile']=mode
                manifest['files']['firmware.stm']=sha(fw)
                for entry in manifest['files']:
                    path='sd2snes/'+entry
                    dst.writestr(path,fw if entry=='firmware.stm' else src.read(path))
                dst.writestr('manifest.json',json.dumps(manifest,indent=2))
                dst.writestr('README-KO.txt',note.replace('\n','\r\n').encode('utf-8-sig'))
        prev='RELEASE' if mode=='release' else 'DEBUG'
        with ZipFile(DEST/name) as z, ZipFile(BASE/'handoff'/f'NES-1462-{prev}-SD-ROOT.zip') as old:
            files=json.loads(z.read('manifest.json'))['files']
            assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==len(files)+2
            assert set(z.namelist())==set(old.namelist())
            assert z.read('sd2snes/firmware.stm')==fw
            assert all(sha(z.read('sd2snes/'+f))==h for f,h in files.items())
            assert {f for f in files if old.read('sd2snes/'+f)!=z.read('sd2snes/'+f)}=={'firmware.stm'}
        hashes[name]=sha((DEST/name).read_bytes())
        print(name,len(fw),flush=True)
    (DEST/'SHA256.txt').write_text(''.join(f'{h}  {k}\n' for k,h in hashes.items()))
    report.update(firmware_bytes=sizes,zip_sha256=hashes)
    (Path(__file__).resolve().parents[1]/'analysis/nes-fps1463.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    package()
