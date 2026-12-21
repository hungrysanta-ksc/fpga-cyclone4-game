# SPDX-License-Identifier: MIT
"""Capture the two games at consecutive NMIs for the VRC split screen tests."""
from pathlib import Path
import sys,struct
from zlib import crc32
from prepare_boards1355 import OUT
from play_cart1148 import controls,capture,pad as buttons
from test_cart1102 import seed

CAP=OUT/'captures'
CARTS={'m21':(0x83,18,17,0),'vrc2a':(0xa1,17,17,0)}
GAMES={'wai':('m21',0x20f150ff),'twin':('vrc2a',0x1afec15f)}


def rom(game):
    folder='test' if game=='wai' else 'nes3'
    return next(f for f in (Path.home()/'Downloads'/folder).glob('*.nes') if crc32(f.read_bytes())==GAMES[game][1])


def pulses(game):
    if game=='wai':
        return dict(start=(8,150,5800,90,0,8),a=(1,180,7212,40,0,8),right=(128,5800,7212,1,0,1))
    return dict(start=(8,90,740,101,0,6),a=(1,126,7212,43,0,6),right=(128,761,7212,150,0,85))


def pad(game,frame):
    return buttons(game,frame,pulses=pulses)


def scene(key):
    game=next(k for k in GAMES if key.startswith(k))
    small=game=='twin'
    state=seed(key,OUT=CAP)
    row=list(map(int,(CAP/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    trace=(CAP/(game+'.states')).read_text().split('FRAME '+str(row[0])+'\n')[1].split('FRAME ')[0]
    m=dict(l.split('=',1) for l in trace.splitlines())
    def get(k):
        v=m['mapper.'+k]
        return int(v=='true') if v in ('true','false') else int(v)
    for i,v in enumerate(row[19:]):
        assert get(f'chrMemoryOffset{4*i}')==((v>>small)&127)*1024
    assert not get('irq.irqEnabled')
    ctrl=get('prgReg0')|(get('prgReg1')<<5)|(get('prgMode')<<10)|((row[10]&(1 if small else 3))<<11)
    ctrl|=get('irq.irqReloadValue')<<13 | get('irq.irqCounter')<<21 | (get('irq.irqPrescalerCounter')&511)<<29
    ctrl|=get('irq.irqEnabledAfterAck')<<39 | get('irq.irqCycleMode')<<40
    struct.pack_into('<Q8sQ',state,33*8,ctrl,bytes(v & (255 if small else 127) for v in row[19:]),get('latch') if small else 0)
    state[20]&=~8
    return state


if __name__=='__main__':
    for key in sys.argv[1:] or GAMES:
        print(key,rom(key).name,flush=True)
        capture(key,OUT=CAP,rom=rom,controls=lambda lua,k:controls(lua,k,pulses=pulses),mirror_mask=132 if key=='wai' else 0)
