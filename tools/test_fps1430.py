# SPDX-License-Identifier: MIT
"""MN4 under sustained tile reads, at two memory clock phases."""
import json
import shutil
import sys
import traceback
from unittest.mock import patch
import test_boards1365 as cart
import status_fps1428 as marker
from board_fps1430 import OUT, TREE, RTL
from test_fps1427 import stress, pins
from spi_fps1414 import run as transfers


def test(key, phase):
    path=RTL/f'phase{phase}'
    if not (path/TREE).exists():
        shutil.copytree(RTL/TREE,path/TREE)
    name=cart.GAMES[key][0]
    chip,_,bits,_=cart.CARTS[name]
    old_run=cart.mm.run

    def run(*args,**kw):
        original=kw['adapt']
        def inject(tb):
            result=stress(phase,bits)(original(tb))
            assert 'done1427=1' in result
            return result
        kw.update(adapt=inject,extra_output='slots.txt')
        return old_run(*args,**kw)

    with patch.multiple(cart.mm,TREE=TREE,run=run):
        cart.play(path,key)
    stats=pins(key,path,cart.OUT/'trial04')
    timing=(path/(key+'-slots.txt')).read_text().splitlines()
    delays=[int(b)-int(a) for a,b in map(str.split,timing)]
    log=(path/(key+'-vsim.log')).read_text(errors='replace')
    line=next(l for l in log.splitlines() if l.startswith('# FILL'))
    values={name:int(s) for name,s in (word.split('=') for word in line.split()[2:])}
    assert 0<values['visible'] and values['replies']==len(delays) and max(delays)<=7
    assert '# PASS SAVE STOP cold LOAD' in log
    assert '# PASS cart SPI' in (path/(key+'-checkpoint-vsim.log')).read_text(errors='replace')
    stats.update(values,profile=f'{chip:02x}',max_cycles=max(delays))
    (path/(key+'-stats.json')).write_text(json.dumps(stats,indent=2))
    print('PASS',key,phase,stats,flush=True)


def epoch():
    # The original NROM/MMC3 fixture pre-dates the 128+128 KiB extension.
    old=cart.spi.run

    def adapt(name,path,top,tb,*args,**kw):
        assert 'bit nrom,m4_small' in tb and 'for(int i=0;i<4;i++)' in tb
        tb=tb.replace('bit nrom,m4_small','bit mt_small,nrom,m4_small')
        tb=tb.replace('for(int i=0;i<4;i++)','for(int i=0;i<5;i++)')
        tb=tb.replace('{nrom,m4_small}=i[1:0];',"mt_small=i==4;{nrom,m4_small}=mt_small ? 2'b01 : i[1:0];")
        tb=tb.replace('loaded_bytes=((nrom', 'loaded_bytes=mt_small ? 262144 : ((nrom')
        return old(name,path,top,tb.replace('epoch 4 shapes','epoch 5 shapes'),*args,**kw)

    with patch.object(cart.spi,'run',adapt):
        cart.epoch(RTL)


def main():
    failed=[]
    for case in sys.argv[1:] or ['marker','epoch','galaga','chip2','gun','arma']:
        print('BEGIN',case,flush=True)
        try:
            if case=='marker':
                with patch.multiple(marker,TREE=TREE,OUT=OUT,RTL=RTL,
                                    transfers=lambda _,**kw: transfers(RTL.name,**kw)):
                    marker.status()
            elif case=='epoch':
                epoch()
            else:
                for phase in (1,2):
                    test(case,phase)
            print('OK',case,flush=True)
        except Exception:
            traceback.print_exc()
            failed.append(case)
    if failed:
        raise SystemExit(str(failed))


if __name__=='__main__':
    main()
