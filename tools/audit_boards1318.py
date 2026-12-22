"""Reconcile both 1317 inventories and inspect possible board families offline."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile
from zlib import crc32

from check_ff12_slot1066 import boot,install,load,fat16
from package_boards1311 import sha,decode
from prepare_boards1311 import REPO,PROBES
from prepare_boards1317 import OUT
from prepare_cart1117 import GAMES,rom

DOWNLOADS=Path.home()/'Downloads'
PLUS=DOWNLOADS/'sd2snes_firmware_v3.0.1'
REPORT=REPO/'analysis'
CURRENT=json.loads((REPORT/'nes-boards1317.json').read_bytes())
ORIGINAL=json.loads((REPORT/'nes-board-plan1311.json').read_bytes())
HISTORY=json.loads((REPORT/'nes-window1303.json').read_bytes())['baseline_boards']
FITS={'nr0':'nes-window1303/fit-nr0','f16':'nes-window1311/pilot03/fit',
      'm4v':'nes-window1316/trial02/fit','mx195u':'nes-window1317/trial06/fit'}


def targets():
    for k in ('kuro','moon'):
        assert crc32(rom(k).read_bytes())==GAMES[k][1]
    slot=DOWNLOADS/'d494ce84-c0000-1b-Moon Cryst.nsv'
    raw=slot.read_bytes()
    header=struct.unpack_from('<9I',raw)
    assert header[:7]==(0x5353454e,1,GAMES['moon'][1],0xc0000,1,17168,2)
    assert header[7:]==(crc32(raw[36:]),crc32(raw[:32])) and len(raw)==17204
    for mode in ('debug','release'):
        disk=fat16()
        def machine():
            m=boot(OUT/'trial01',mode,disk,rom('moon').name)
            m.rom(header[2])
            for sym,n in [('nes_board_id',0x9f),('nes_cart_battery',0)]:
                m.u.mem_write(m.sym[sym],bytes([n]))
            m.u.mem_write(m.sym['nes_cart_bytes'],struct.pack('<I',header[3]))
            m.state=bytearray(header[5])
            m.battery=bytearray(8192)
            return m
        install(machine(),raw,slot.name)
        m=machine()
        assert load(m,0) and not m.flags and not m.writes and m.state==raw[36:]
    return {k:dict(rom_crc32=f'{GAMES[k][1]:08x}',start='RUN' if k=='kuro' else 'RUN after LOAD STATE',
                   input='none',seconds=60,primary_seconds=[0 if k=='kuro' else 30,60],
                   measured_fps=None,**({} if k=='kuro' else dict(slot=1,copy='b',generation=2,
                   slot_sha256=sha(raw),payload_crc32=f'{header[7]:08x}',arm_fat_load=['debug','release'])))
            for k in ('kuro','moon')}


def directory(n,mode):
    if n in FITS:return PROBES/FITS[n]
    p=HISTORY[n]
    return (PROBES/p.get(mode+'_inputs',p['inputs'])).parent


def inputs(folder):
    root=folder/'inputs'
    assert root.is_dir(),root
    return {p.relative_to(root).as_posix():sha(p.read_bytes()) for p in root.rglob('*')
            if p.is_file() and p.suffix.lower() in ('.sv','.svh','.v','.vh','.vhd','.vhdl','.hex','.mif','.qsf','.sdc')}


def inventory():
    by_mode={}
    for mode,meta in CURRENT['archives'].items():
        archive=OUT/'handoff'/meta['zip']
        assert sha(archive.read_bytes())==meta['sha256']
        boards={}
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))['files']
            for f in CURRENT['installed_images']:
                n=f[4:-4]
                blob=z.read('sd2snes/'+f)
                path=directory(n,mode)
                rbf=path.parent/'image/board.rbf' if n=='m4b' else path/'board.rbf'
                assert sha(blob)==manifest[f] and decode(blob)==rbf.read_bytes(),(mode,n,path)
                boards[n]=sha(blob)
        assert len(boards)==len(set(boards.values()))==63
        by_mode[mode]=boards
    return sorted(k for k in boards if by_mode['debug'][k]!=by_mode['release'][k])


def plus():
    c=(PLUS/'source/src/nes.c').read_text(errors='replace')
    verilog=PLUS/'source/verilog'
    tables={}
    for field,name in [('s','nes'),('b','nes_mmc3'),('k','nes_k'),('','nes_mmc5'),('','nes_fds')]:
        q=(verilog/('sd2snes_'+name)/'main.qsf').read_text(errors='replace')
        if field:
            ids=re.search(r'nes_maps_'+field+r'\[\]\s*=\s*\{([^}]*)\}',c)[1]
            ids=list(map(int,re.findall(r'\d+',re.sub(r'/\*.*?\*/','',ids,flags=re.S))))
        else:ids=[5] if name=='nes_mmc5' else []
        tables[name]=dict(mapper_ids=ids,bytes=(PLUS/'sd2snes'/('fpga_'+name+'.bi3')).stat().st_size,
                          omitted=sorted(set(re.findall(r'VERILOG_MACRO "(NES_NO_\w+)',q))))
    assert 'if(mapper == 5) return FPGA_NES_MMC5' in c and 'nes_mmc5_ok' in c
    return tables


def resources(k):
    p=directory(k,'debug')
    archive={'f16':'nes-boards1311','m4v':'nes-boards1316','mx195u':'nes-boards1317'}.get(k,p.parent.name)
    record=json.loads((REPORT/(archive+'.json')).read_bytes())
    if k=='m4b':
        t=record['timing']
        row=dict(LE=t['le'],LAB=t['labs'],M9K=t['m9k'],min_slack_ns=min(t['slack_ns'].values()))
        digest=record['programmer']['rbf_sha256']
        rbf=p.parent/'image/board.rbf'
    else:
        if k in FITS:row=record['fit']
        elif k in ('m5g','m5p'):row=record['boards']['gaiden' if k=='m5g' else 'z2']['quartus']
        elif 'board' in record and isinstance(record['board'],dict) and 'LAB' in record['board']:row=record['board']
        else:row=record['boards'][k]
        digest=row.get('rbf_sha256',record.get('rbf_sha256'))
        rbf=p/'board.rbf'
    assert digest==sha(rbf.read_bytes()),(k,archive)
    return dict(record=archive,**{f:row[f] for f in ('LE','LAB','M9K','min_slack_ns')})


# Each step consumes only images still present after the preceding step.
STEPS=[
 ('txs_select','m4lc txs'),
 ('horizontal_prg','m4lc m4sc'),
 ('startup_mirror','m4lc m4v'),
 ('bandai_159','b159 b159x'),
 ('taito_chr','t48 t48x'),
 ('vrc4_wiring','v23s vrc4b')]
HOLD={
 'mmc5_storage_and_irq':'m5 ex5 ex5w ex5r ex5s m5s m5d m5z m5g m5p',
 'mmc1_wram_and_banks':'m1 sx sx16 tb su s1rom ser32',
 'mmc3_capture_or_memory_layout':'tf m4tv m4sh m4-32 m4b hkrom chrram chrrom',
 'mixed_chr_or_latches':'191 192 m12 m165 m165x mx195u',
 'discrete_masks_and_bus_conflicts':'nr0 m3 cn128 m7 ax256 cd11 uorb unh ux512',
 'vrc_irq_and_register_wiring':'m21 vrc2a v23l vrc4d vrc6 vrc7b',
 'bandai_serial_save':'b16e f16',
 'sunsoft_sink_and_chr':'fm1 fme',
 'separate_logic':'m10 m190 n163'}


def assess():
    names=[f[4:-4] for f in CURRENT['installed_images']]
    notes={k:reason for reason,keys in HOLD.items() for k in keys.split()}
    for step,keys in STEPS:
        for k in keys.split():
            assert k not in notes or notes[k]=='txs_select'
            notes.setdefault(k,step)
    assert sorted(names)==sorted(notes)
    trees={k:inputs(directory(k,'debug')) for k in names}
    board={k:dict(group=notes[k],sink=trees[k]['sink-program.hex'][:12],**resources(k)) for k in names}
    def changed(a,b):
        x,y=trees[a],trees[b]
        return sorted(p for p in x.keys()|y.keys() if x.get(p)!=y.get(p))
    comparisons=Counter(len(changed(a,b)) for a,b in combinations(names,2))
    assert not comparisons[0] and sum(comparisons.values())==1953
    remaining=set(names)
    candidates=[]
    for step,pair in STEPS:
        a,b=pair.split()
        assert a in remaining and b in remaining
        remaining.remove(b)
        candidates.append(dict(step=step,baseline_images=[a,b],if_all_pass=len(remaining),
                               different_inputs=changed(a,b)))
    assert candidates[0]['different_inputs']==['cart_nrom.sv','nes_rom_spi.sv']
    for f,old,new,n in [('cart_nrom.sv',b"32'd4)",b"32'd118)",1),
                        ('nes_rom_spi.sv',b"snapshot<={8'h98,",b"snapshot<={8'h9e,",2)]:
        x,y=((directory(k,'debug')/'inputs'/f).read_bytes() for k in ('m4lc','txs'))
        assert x.count(old)==n and x.replace(old,new)==y
    return dict(boards=board,lab_counts=dict(sorted(Counter(v['LAB'] for v in board.values()).items())),
                full_m9k=sum(v['M9K']==56 for v in board.values()),
                pair_distance=dict(sorted(comparisons.items())),candidates=candidates)


if __name__=='__main__':
    report=dict(edition=1318,baseline=1317,targets=targets(),plus_3_0_1=plus(),**assess(),
                debug_release_differ=inventory(),already_retired=['unv','uorom'],
                already_combined={'f16':['fcg','fcgx'],'m4v':['m4sv','m4lv'],'mx195u':['mx195','mx195s']},
                scope='Both ZIPs compared with local RBFs. Pair distances and historical fit counts use debug builds. No candidate has been fitted. No hardware timing or FPS measured.')
    (REPORT/'nes-board-audit1318.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(report['lab_counts'],report['full_m9k'],report['debug_release_differ'])
