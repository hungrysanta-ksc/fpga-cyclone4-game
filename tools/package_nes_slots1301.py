# SPDX-License-Identifier: MIT
"""Regression build for the E9 terminal-record bug. Keep the FPS gate separate."""
from unittest.mock import patch
from binascii import crc_hqx
from hashlib import sha256
import sys
import package_nes_slots1300 as sd
from stage_nes_slots1301 import BOARD, ROOT, FINAL, LINK
from report_nes_slots1294 import profile, screen
from report_nes_slots1299 import previous, check_driver, digest, NAME

def vectors():
    old=bytes.fromhex((ROOT/'final-release-reject1-e9.txt').read_text().splitlines()[-1].split()[1])
    fixed=[bytes.fromhex(row.split()[1]) for row in (ROOT/'final-debug-skip1-e9.txt').read_text().splitlines()
           if row.startswith('22 ')]
    assert len(fixed)==2 and fixed[0]==fixed[1]
    assert old[4:-4]==fixed[0][7:-4]+fixed[0][4:7]
    for name,p in [('old',old),('fixed',fixed[0])]:
        assert p[:4]==bytes.fromhex('e968000f') and len(p)==112
        assert crc_hqx(p[4:-4],65535)==int.from_bytes(p[-4:-2],'big')
        (ROOT/f'{name}.hex').write_text(p[4:-4].hex(' '))
    return [sha256(p).hexdigest() for p in (old,fixed[0])]

def verify():
    root=FINAL/NAME
    cases,links,skips,totals={},{},{},{}
    for mode in sd.MODES:
        binary=LINK/mode/'link/src/obj-nes-100/sd2snes.bin'
        links[mode]=dict(size=binary.stat().st_size,sha256=digest(binary),
                         crc_cases=previous.check_crc(binary),driver_tests=check_driver(binary.with_suffix('.elf')))
        assert links[mode]['size']<=212992
        for phase in (24,6):
            for scene in ('title','stage'):
                key=f'{mode}-{scene}-{phase}'
                sub=f'{NAME}-{mode}-{scene}dwt-{phase}'
                a,x=profile(BOARD/'final'/NAME/sub)
                b,y=profile(root/sub)
                assert a['ppu_hash']==b['ppu_hash'] and a['rom_reads']==b['rom_reads']
                assert all(i['ppu']==j['ppu'] for i,j in zip(x,y,strict=True))
                assert b['latest']<=246 and all(v['last_dma']<=v['pub']<v['ack'] for v in y)
                if scene=='stage':
                    assert len(y)==71
                    totals[key]=(68,b['vblanks'])
                cases[key]=dict(after=b,before=a)
            for seed in range(1,5):
                key=f'skip{seed}-{mode}-stagedwt-{phase}'
                info,rows=profile(root/key)
                assert len(rows)==71 and info['latest']<=246
                assert all(v['last_dma']<=v['pub']<v['ack']<v['ea'] for v in rows)
                skips[key]=[len(rows),info['latest'],info['last_ack']]
    for seed,g in ((1,22),(3,25),(4,26)):
        last=(ROOT/f'final-release-reject{seed}-e9.txt').read_text().splitlines()[-1]
        assert int(last.split()[0])==g and bytes.fromhex(last.split()[1])[-10:-4]==bytes([131,g,0,130,g,0])
    with patch.object(previous,'SUB',LINK.resolve()):
        safety=previous.safety(root)
    result=dict(cases=cases,links=links,sink=digest(FINAL/'column/sink-program.hex'),safety=safety,
                scope='ARM CPI3, modeled SPI/ROM and Mesen 65816. Skip sequences are synthetic. Not hardware FPS.')
    return result,skips,screen(totals)

def main():
    proof,skips,cadence=verify()
    blob,report=sd.validate(lambda:proof,LINK,FINAL)
    assert 'PASS E9 nonfinal END, STOP, valid END' in (ROOT/'bench.txt').read_text()
    report.update(edition=1301,comparison=1300,reused_board=1300,regression_only=True,
                  cadence_30=cadence,skip_fields=['frames','latest_publication_line','last_ack'],
                  skips=skips,old_reject_generations=[22,25,26],e9_sha256=vectors())
    sd.export(blob,report,ROOT,LINK)

if __name__=='__main__':
    if sys.argv[1:]==['vectors']: vectors()
    else: main()
