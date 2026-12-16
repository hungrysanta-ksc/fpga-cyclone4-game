# SPDX-License-Identifier: MIT
"""Audit both linked candidates and the unchanged M4B program. No game bytes exported."""
from stage_nes_hybrid1275 import OUT, OLD, BOARD
from check_nes_hybrid1275 import run as plans
from elftools.elf.elffile import ELFFile
from menu_nes_live1264 import expand
from pathlib import Path
from hashlib import sha256
import json, re, sys, zipfile
from check_tenchi1071 import inspect_plans
from play_cart1104 import GAMES,CARTS,rom
from plan_cart1106 import fields,execute,blocks
from wire_nes_hybrid1275 import compare_links
from replay_nes_hybrid1275 import SAMPLES
from package_cart1113 import compare_picture
import shutil


def pixels(n,root,folder):
    path=folder/str(n)
    parts=fields('smb3',OUT=path,edition=1275)
    pins=(path/'smb3-pins.txt').read_bytes()
    pts=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pts)==57344
    d=rom('smb3').read_bytes()
    pattern=d[16+16384*d[4]:]
    return {mode:execute(root,mode,'smb3',parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=inspect_plans({'smb3':pts},pattern,explicit_alt=True)) for mode in ('debug','release')}
from check_cart1102 import run,Machine,fat16,classify,debug_crc
from play_cart1104 import CARTS,rom
def verify_sd(root):
    d=rom('smb3').read_bytes()
    board=CARTS['m4b'][0]
    assert board==0x95
    for mode in ('release','debug'):
        assert classify(Machine(root/mode/'link/src',fat16()),d[:16],len(d))==board
    assert debug_crc(d,root,board)==1
    return run(board,root,1,raw=d,image='/sd2snes/nes-m4b.bi3',slot_replies=[bytes([board,0x82,0])+(len(d)-16).to_bytes(3,'big')])

def fit_info(path):
    fit=(path/'board.fit.summary').read_text(errors='replace')
    assert 'Fitter Status : Successful' in fit
    sta=(path/'board.sta.summary').read_text(errors='replace')
    worst={}
    for typ,slack,tns in re.findall(r"Model ([^']+?) '[^']+'\s+Slack : ([-.0-9]+)\s+TNS   : ([-.0-9]+)",sta):
        assert float(slack)>=0 and float(tns)==0
        worst[typ]=min(worst.get(typ,1e6),float(slack))
    assert {'Setup','Hold'}<=worst.keys()
    report=(path/'board.sta.rpt').read_text(errors='replace')
    ports=re.findall(r'; Unconstrained (Input|Output) Ports +; +(\d+) +; +(\d+) +;',report)
    assert len(ports)==2
    info=dict(slack_ns=worst,unconstrained_setup_hold_ports=ports)
    for k,field in [('le','Total logic elements'),('bits','Total memory bits')]:
        info[k]=int(re.search(field+r' : ([\d,]+)',fit)[1].replace(',',''))
    rpt=(path/'board.fit.rpt').read_text(errors='replace')
    info['m9k']=int(re.search(r'; M9Ks +; +(\d+) /',rpt)[1])
    return info

def linked(root,mode):
    obj=root/mode/'link/src/obj-nes-100'
    with (obj/'sd2snes.elf').open('rb') as h:
        high=max(s['p_paddr']+s['p_filesz'] for s in ELFFile(h).iter_segments()
                 if s['p_type']=='PT_LOAD' and s['p_filesz'] and 0x800c000<=s['p_paddr']<0x8040000)
    fw=(obj/'firmware.stm').read_bytes()
    assert high-0x800c000==len(fw)<=0x34000
    return dict(firmware_sha256=sha256(fw).hexdigest(),flash_bytes=len(fw),free=0x8040000-high)

def report(root,game,fit):
    board=(BOARD.parent/'board.rbf').read_bytes()
    with zipfile.ZipFile(OLD/'NES-1160-DEBUG-SD-ROOT.zip') as z:
        assert expand(z.read('sd2snes/nes-m4b.bi3'))==board
    result=dict(baseline=1160,edition=1275,board='M4B',rom_crc='5a04eed7',
                baseline_rbf_sha256=sha256(board).hexdigest(),fit=fit_info(fit/'output_files'),
                sd=verify_sd(root),modes={},samples={})
    for kind in ('exit','resume','load','turbo'):
        assert 'PASS' in (OUT/f'menu-{kind}.log').read_text(errors='replace')
    result['menu_mesen']=['exit','resume','load','turbo']
    packets=[]
    for n in SAMPLES:
        parts=fields('smb3',OUT=game/str(n),edition=1275)
        for _ in range(3):
            packets.append(blocks(parts,generation=len(packets)+1))
    for mode in ('debug','release'):
        data=plans(root,mode,game)
        rows=data['stage']
        info=linked(root,mode)
        info.update(base=sum(r['base'] for r in rows),candidate=sum(r['insns'] for r in rows),
                    fast_frames=[r['frame'] for r in rows if r['fast']],
                    switches=sum(a['fast']!=b['fast'] for a,b in zip(rows,rows[1:])),
                    guards=data['guards'],recovery=data['recovery'],fast_samples=[t['sample'] for t in data['transitions'] if t['fast']])
        for flag,label in ((False,'fallback'),(True,'eligible')):
            selected=[r for r in rows if r['fast']==flag]
            info[label]=dict(count=len(selected),base=sum(r['base'] for r in selected),
                             candidate=sum(r['insns'] for r in selected))
        info['stage_wire']=compare_links(root,mode)
        info['snapshot_wire']=compare_links(root,mode,packets)
        assert [i+904 for i in info['stage_wire']['fast']]==info['fast_frames']
        result['modes'][mode]=info
    assert result['modes']['release']['fast_frames']==result['modes']['debug']['fast_frames']
    for n in SAMPLES:
        log=(game/str(n)/'replay-1275-smb3-vsim.log').read_text(errors='replace')
        assert '# PASS replay' in log and '# Errors: 0,' in log
        r=pixels(n,root,game)
        assert r['debug']==r['release'] and r['debug']['valid'] and not r['debug']['reconstructed_mismatches'],r
        # Frame-end precedes the NMI snapshot. Compare the next rendered
        # field, not the already drawn one. Retain both adjacent controls.
        location=game/str(n)
        ref=location/'following'
        ref.mkdir(exist_ok=True)
        row=r['debug']
        row['mesen_mismatches']={}
        for i in (1,3,2):
            shutil.copyfile(location/f'next{i}.png',ref/'smb3.png')
            size,diff=compare_picture(location,'smb3')
            assert size==57344
            row['mesen_mismatches'][i]=len(diff)
        row['mesen_lines']=sorted(set(y for x,y,a,b in diff))
        row['capture']=next(s[2:] for s in log.splitlines() if s.startswith('# CAPTURE '))
        assert 'valid=1 errors=0000000 patcherr=00' in row['capture']
        result['samples'][n]=row
    state=(game/'1440/smb3-vsim.log').read_text(errors='replace')
    assert 'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels' in state
    result.update(source_stop_reload=True,stage_frames=[905,975],measurement='Thumb block estimates: planner only and linked ARM runtime with synthetic SPI peer, no wire time',
                  continuous_snes_timing=False,hardware_fps=None)
    return result

if __name__=='__main__':
    out=report(*[Path(p).resolve() for p in sys.argv[1:4]])
    (Path(__file__).resolve().parents[1]/'analysis/nes-window1275.json').write_text(json.dumps(out,indent=2)+'\n')
