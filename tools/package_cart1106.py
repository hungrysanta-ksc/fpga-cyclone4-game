"""Bind six native play/restore tests and the two opening scenes to the replacement boards."""
from collections import Counter
import json
from package_cart1104 import package
from prepare_cart1106 import OUT, PRIOR, ROOT, CARTS, GAMES, ARGS, scene
from replay_cart1106 import EXTRA
from plan_cart1106 import fields,verify
from package_nes_kirby1027 import digest


def display_checks(games):
    replay=json.loads((OUT/'raster.json').read_bytes())
    assert set(replay)==set(games)|set(EXTRA)|{'chip2-clip'}
    signals={}
    for name,result in replay.items():
        assert len(result['1106'])==2 and result['1106'][1].endswith('valid=1'),(name,result)
        if name in ('joe','joe-start','chip2','chip2-title','chip2-clip'):
            assert result['1105'][1].endswith('valid=0'),name
        else:
            assert result['1105'][1].endswith('valid=1'),name
        if name=='chip2-clip':
            continue
        data=(OUT/(name+'-pins.txt')).read_bytes()
        masks=Counter()
        scan=[[] for _ in range(224)]
        for row in data.splitlines():
            _,value,line,dot,color=row.split()
            masks[f'{(int(value,16)>>193)&255:02x}']+=1
            y=int(line,16)-8
            if 0<=y<224 and 2<=int(dot,16)<=257:scan[y].append(int(color,16))
        assert all(len(row)==256 for row in scan)
        parts=fields(name)
        raw=blank=0
        for y,descriptor in enumerate(parts[4]):
            if descriptor>>49&1:
                offset=(descriptor>>50&7)*256
                assert scan[y]==parts[7][offset:offset+256],(name,y,'raw')
                raw+=1
            elif descriptor>>36&255==0:
                assert scan[y]==[parts[5][(descriptor>>44&31)*32]]*256,(name,y,'backdrop')
                blank+=1
        signals[name]=dict(sha256=digest(data),mask_samples=masks,
                           checked_raw_pixels=256*raw,checked_backdrop_pixels=256*blank)
    assert signals['joe-start']['mask_samples']['10']>0
    assert signals['chip2-title']['mask_samples']['1a']>0
    pixels=json.loads((OUT/'clip.json').read_bytes())
    assert len(pixels)==4 and all(len(row)==16 for row in pixels)
    raw_menu=json.loads((OUT/'raw-menu.json').read_bytes())
    assert 'missing' in raw_menu['1105'] and 'restored' in raw_menu['1106']
    return dict(replay=replay,signals=signals,left_edge_rgb=pixels,planner=verify(),raw_mode_menu=raw_menu,
        scope='One field per NMI seed. chip2-clip overrides left mask bits for a directed test only. Mode 3 menu test uses a mailbox fixture. Physical mode at L+R unknown.')


if __name__=='__main__':
    games={k:v for k,v in GAMES.items() if v[0] in CARTS}
    previous=json.loads((ROOT/'analysis/nes-cart1105.json').read_bytes())
    desc={r['game']:r['scene'] for r in previous['gameplay_roundtrips'] if r['game'] in games}
    for key in games:
        assert (OUT/(key+'.trace')).read_bytes()==(PRIOR/(key+'.trace')).read_bytes()
    package(edition=1106,OUT=OUT,PRIOR=PRIOR,CARTS=CARTS,GAMES=games,scene=scene,ARGS=ARGS,
            descriptions=desc,reference_dir=OUT.parent/'nes-cart1104',replace_boards=True,
            extra=display_checks(games))
