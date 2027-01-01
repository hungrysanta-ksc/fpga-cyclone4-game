# SPDX-License-Identifier: MIT
from scene_fps1482 import OUT
import check_fps1479 as ref
from check_fps1473 import q,fold,patch,run
import json
from check_nes_hybrid1275 import V,words
from check_review1468 import packet,blocks
from arm_fps1482 import BASE,PRIOR
from scene_fps1482 import CRC,save,rom
from check_surom1085 import state
from copy import deepcopy

def load(n):
    with patch.object(ref,'OUT',OUT/f'rtl{n}'):
        return ref.frames_for('m36','release')[0]

def panel(p,bank,scroll,oam,count):
    # Validate actual transparent map and sprite output even on blank
    # rows by decoding their colors with both output layers enabled.
    p=list(p)
    p[4]=[v if v>>49&1 or v>>36&24 else v|(24<<36) for v in p[4]]
    return fold(p,bank,scroll,oam,count)

def replay(root,mode,frames,board=124,encoder=blocks,expect_error=False):
    steps=[]
    class Trace(q.c.Trial):
        def play_frame(self,n):
            try:return super().play_frame(n)
            finally:
                v=self.layout['nes_native_video165']
                steps.append({k:words(self,V+v[k],1) for k in ('groups','error','objects','patch_count')})
    with patch.object(q.c,'Trial',Trace),patch.object(q.b,'fold',panel),patch.object(q.c.video,'blocks',encoder):
        try:
            result,tx,cost=run(root,mode,frames,board)
        except AssertionError:
            if not expect_error or not steps or steps[-1]['error']!=5:raise
            return steps
    assert not expect_error and len(steps)==len(frames) and not any(d['error'] for d in steps)
    return dict(steps=steps,pixels_sha256=result['pixels_sha256'])

def check():
    root=OUT/'fixed'
    samples=[432,433,434,435,465,470,482,500,500,500]
    frames=[load(n) for n in samples]
    assert all(len(f[2])==57344 for f in frames)
    result=dict(samples=samples,previous={},shift_guard={})
    translated=deepcopy(frames[-1])
    assert not any(v>>15&31 for v in translated[0][4])
    translated[0][4][50]|=1<<15
    game=save(CRC,3,1).read_bytes()[36:]
    assert len(game)==21264
    for mode in ('release','debug'):
        prev=BASE/'edge' if mode=='release' else PRIOR/'fixed'
        result['previous'][mode]=replay(prev,mode,frames[-1:],expect_error=True)
        assert state(124,CRC,len(rom(CRC).read_bytes())-16,len(game),root=root,mode=mode,
                     has_battery=True,gameplay=game,header_battery=bool(rom(CRC).read_bytes()[6]&2),check_lengths=True)==game
        result['shift_guard'][mode]=replay(root,mode,[translated],expect_error=True)
        report=replay(root,mode,frames)
        print(mode,report,flush=True)
        assert report['steps'][-1]['groups']==30
        result[mode]=report
    assert result['release']==result['debug']
    (root/'transition.json').write_text(json.dumps(result))


def cross():
    root=OUT/'fixed'
    ids=json.loads((root/'selectors.json').read_bytes())
    frames=[load(500)]
    result={'profiles':{}}
    # Same captured input, remapped for wide tag profiles. Not a ROM routing test.
    for i,k in ids.items():
        encoder=packet if k in ['v4c','jbr','m5a','x5u','m12'] else blocks
        report=replay(root,'release',frames[-1:],int(i),encoder)
        result['profiles'][i]=report['steps'][0]['groups']
        print(i,k,result['profiles'][i],flush=True)
    (root/'cross.json').write_text(json.dumps(result))

if __name__=='__main__':
    import sys
    if 'cross' in sys.argv:cross()
    else:check()
