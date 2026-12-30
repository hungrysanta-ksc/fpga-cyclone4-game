# SPDX-License-Identifier: MIT
"""Compare linked final ARM HDMA expansions, maps, scroll, sprites and source pixels."""
from hashlib import sha256
from unittest.mock import patch
import json, struct, sys
import scenes1458cpu as replay

SCENES=replay.OUT
ROOT=SCENES.parent
CPU=replay.check.rx.cpu
play=CPU.Trial.play_frame


def expand(row):
    values=[]
    starts=[]
    for off in range(0,81,5):
        count=row[off]
        if not count:
            assert len(values)==224*4 and not any(row[off:])
            return bytes(values),starts
        assert count<=127 and off<=75
        starts.append(len(values)//4)
        values.extend(row[off+1:off+5]*count)
    raise AssertionError("unterminated table")


def run(label,mode,key,game,frames):
    tables=[]
    def record(self,*args,**kwargs):
        valid=play(self,*args,**kwargs)
        assert valid
        raw=frames[len(tables)][0][7]
        row=[]
        if raw:
            base=CPU.video.V+2048
            data=bytes(self.uc.mem_read(base,250))
            if any(data[:81]):
                sizes=struct.unpack_from('<3H',data,244)
                for i,size in enumerate(sizes):
                    value,starts=expand(data[81*i:81*(i+1)])
                    assert size==5*len(starts)+1
                    if row:
                        assert starts==row[0][1]
                    row.append((value,starts))
        tables.append(row)
        return valid
    with patch.object(CPU.Trial,'play_frame',record):
        result=replay.linked(ROOT/label,mode,game,key,frames[0],frames=frames)
    assert len(tables)==len(frames)
    return *result,tables


def check(key):
    sequence=key=='catseq'
    meta=json.loads((SCENES/('sequence.json' if sequence else f'link-{key}.json')).read_bytes())
    game='cat' if sequence else meta['game']
    keys=meta['keys'] if sequence else [key]*3
    frames=[replay.frame(game,k) for k in keys] if sequence else [replay.frame(game,key)]*3
    old=run('aligned','release',keys[0],game,frames)
    assert sha256(old[0]).hexdigest()==meta['feed_sha256']
    new=run('repeat','release',keys[0],game,frames)
    assert run('repeat','debug',keys[0],game,frames)==new
    assert new[1:3]==old[1:3] and new[2]==meta['pixels_cgram']
    assert len(new[0].splitlines())==meta['packets']
    rows=[]
    for a,b in zip(old[3],new[3],strict=True):
        assert len(a)==len(b)
        for (v,start),(w,updated) in zip(a,b,strict=True):
            assert v==w
        if b:
            rows.append([a[0][1],b[0][1]])
    result=dict(packets=len(new[0].splitlines()),feed_sha256=sha256(new[0]).hexdigest(),
                previous_sha256=meta['feed_sha256'],table_boundaries=rows,profiles=2,
                pixels_cgram=new[2])
    (ROOT/'repeat'/f'feed-{key}.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',key,result['packets'],rows[:1],flush=True)


if __name__=='__main__':
    for k in sys.argv[1:] or (*replay.CASES,'catseq'):
        check(k)
