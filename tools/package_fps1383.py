# SPDX-License-Identifier: MIT
"""Compare actual ARM links and the two queue models. Package only the verified link."""
from arm_fps1383 import OUT,LAST,BASE,RTL,NAME,REPO,sys
from package_fps1381 import summarize,finish,sha,statistics,json

def load(path):
    return json.loads(path.read_bytes())

def package(trial):
    arm=OUT/trial
    previous=load(REPO/'analysis/nes-fps1382.json')
    hw=load(REPO/'analysis/nes-hardware1382.json')
    r=dict(edition=1383,archives={},hardware1382=hw['hardware1382'],hardware1383=None,
           build=dict(arm=trial,board='1379/'+RTL.name,baseline=1382),
           scope='D1 replay, ARM firmware, modeled SPI and Mesen 65816. Queue service sensitivity separate. No physical FPS claim.')
    for k in ('checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal','samples','scene'):
        r[k]=load(arm/(k+'.json'))
    for key,ref,count in (('scene','prior',2),('samples','previous',5)):
        assert len(r[key])==count
        for name,case in r[key].items():
            assert case['debug']==case['release']
            assert case['debug']['screen']==case[ref]['screen']
            assert case['debug']['reconstructed_mismatches']==(41 if name=='u2940' else 0)
    r['verified']=load(RTL/'verified.json')
    assert r['verified']==previous['verified']
    assert r['verified']['image_sha256']==sha((RTL/NAME).read_bytes())
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    from results_fps1383 import display,blank,equality,collect
    r['mask']=blank()
    r['d1']={str(k):{key:[len(blocks),sum(len(raw)//2 for _,raw in blocks)] for key,blocks in load(OUT/f'wire{k}/d1.json').items()} for k in [1447,3327,3359,849]}
    r['expanded']=equality(trial)
    r['timing']={n:summarize(BASE if n=='map15' else OUT/n)
                 for n in ('map15','loan','close_front','pair_early','early','early_copy','early_copy_check',
                           'early_check','early_interval','early_tail','early_cut','early_drain','early_drain_ack','early_drain_repeat','early_drain_long')}
    for mode in ('debug','release'):
        assert r['timing'][trial][mode]['sha256']==r['checks'][mode]['sha256']
    groups={'20-25':[1447,1470,-1470],'45-50':[2910,2970,-2970,3000],'55-60':[3327,3359]}
    r['regular']=display(['map15',trial],groups)
    r['feedback']=display(['map15','early_drain','early_drain_ack',trial],
                          {'20-25':[1447,1470],'45-50':[2910,2970],'55-60':[3327,3359]},True)
    r['transition']={n:collect(n,[849],(61100,)) for n in ('map15',trial)}
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1383.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OUT.parent/'nes-window1380',LAST)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1383.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':package(sys.argv[1])
