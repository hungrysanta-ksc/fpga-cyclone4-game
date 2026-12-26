# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the final 27-image set."""
from prepare_fps1392 import OUT,BASE,LAST,RTL,REPO,sys
from package_fps1388 import check_board,load,finish,json
from statistics import mean
from hashlib import sha256

pairs='1825/14750 1825/15000 1825/15250 1827/12000 1827/16500 1862/19000 1862/27500 1862/27750 1862/28000 2110/25500 2110/25750 2110/26000 2319/37320 2319/38000 1646/12500 1646/13000 -2970/12000 -2970/13000 2873/14000 2910/8000 3000/14000 3338/7000 3338/58000 3320/19000'.split()
def row(name,mode,end,offer):
    case=f'{end}-{offer}-{mode}'+('-dirty' if end==1646 else '')
    path=OUT/'timing'/name/case
    data=load(path/'row.json')
    data['feedback']=load(path/'receipt.json')
    return data

def timing(r,arm):
    import re
    gate=(OUT/'fit01/burst-vsim.log').read_text(errors='replace')
    r['burst']=re.findall(r'PASS burst1392 case=\s*(\d+) phase=\s*(\d+) writes=\s*4096',gate)
    assert sorted(r['burst'])==[(str(i),str(j)) for i in range(4) for j in range(4)] and 'Errors: 0' in gate
    r['backdrop']=load(arm/'backdrop.json')
    r['blank_time']=load(arm/'blank-time.json')
    assert len(r['blank_time'])==4 and all(v['consumer']['line']<=246 and v['consumer']['vb']<=2 for v in r['blank_time'].values())
    assert r['backdrop']['blocks']==14 and r['backdrop']['debug']==r['backdrop']['release']
    assert r['backdrop']['debug']['reconstructed_mismatches']==0
    assert 'PASS replay normal=0 blank=224 raw=0 clip=0 valid=1' in (OUT/'fit01/wide1/replay-1117-u1829-vsim.log').read_text(errors='replace')
    r['capture']={}
    for end in (1825,1827):
        for k,blocks in load(LAST/f'bus/u{end}/d1.json').items():
            r['capture'][k]=len(blocks)
    assert r['capture']==dict(u1821=19,u1823=19,u1825=19,u1827=15)
    r['depth']=load(arm/'depth.json')
    assert r['depth']==dict(total=226,admit=133,over=93)
    assert len(r['poison'])==8
    r['timing']={}
    for pair in pairs:
        end,offer=map(int,pair.split('/'))
        group=('25-30' if end==1646 else 'transition' if end in (1825,1827) else
               '30-40' if end in (1862,2110,2319) else '55+' if end>3300 else '45-50')
        rows=r['timing'].setdefault(group,{})
        for mode in ('debug','release'):
            vals={}
            for name in ('base',arm.name):
                v=row(name,mode,end,offer)
                vals[name]=dict(terminal_us=v['e9_us'][-1],seal_us=v['seal'],wire=v['wire'],
                   digest=v['payloads'],tiles=v['tile_order'],feedback=v['feedback'],rx=v['input'],d2_us=v['d2'],
                   **{k:v['consumer'][k] for k in ('line','vb','ack_interval_ms','seal_head','pub')})
            a,b=vals.values()
            assert all(a[k]==b[k] for k in ('digest','tiles','wire'))
            assert b['vb']<=a['vb']
            rows[f'{end}/{offer}/{mode}']=vals
    for group,rows in r['timing'].items():
        for name in ('base',arm.name):
            rs=[v[name] for v in rows.values()]
            print(group,name,len(rs),sum(x['vb'] for x in rs),sum(x['line']>246 for x in rs),
                  *(round(mean(x[k] for x in rs),4) for k in ('terminal_us','seal_us','ack_interval_ms')))
        for key,(a,b) in ((key,v.values()) for key,v in rows.items()):
            if a['vb']!=b['vb'] or b['line']>246:print(key,a['vb'],b['vb'],b['line'],round(b['ack_interval_ms']-a['ack_interval_ms'],3))
    r['isolated']={}
    for end,offer in ((1862,27500),(2110,25500),(2319,37320),(1825,15000),(3338,7000)):
        values=r['isolated'][end]={}
        for name in ('base','rx','quiet','arm01','arm03',arm.name):
            key=f'{end}-{offer}-debug'+('-dirty' if end==1646 else '')
            v=load(OUT/'timing'/name/key/'row.json')
            values[name]=[v['e9_us'][-1],v['seal'],v['consumer']['line'],v['consumer']['vb'],load(OUT/'timing'/name/key/'receipt.json')['e0']]
    def totals(name):
        rows=[v[name] for v in r['timing']['30-40'].values()]
        return dict(d1_wait_us=mean(v['rx']['first_d1_after_offer_us'] for v in rows),
                    rx_us=mean(v['rx']['d1_to_confirm_us'] for v in rows),
                    e0=sum(v['feedback']['e0'] for v in rows),
                    e0_ms=sum(v['feedback']['wire_ms'] for v in rows),
                    d2_us=mean(v['d2_us'] for v in rows),
                    ack_ms=mean(v['ack_interval_ms'] for v in rows))
    r['totals']={n:totals(n) for n in ('base',arm.name)}
    for k in ('d1_wait_us','e0','e0_ms','d2_us','ack_ms'):
        assert r['totals'][arm.name][k]<r['totals']['base'][k]
    print(r['totals'])

def package(arm):
    previous=load(REPO/'analysis/nes-fps1391.json')
    hw=load(REPO/'analysis/nes-hardware1391.json')
    r=dict(edition=1392,archives={},hardware1391=hw['hardware1391'],hardware1392=None,
           physical_baseline=hw['focus']['1391'],build=dict(arm=arm.name,board='1392/fit01',baseline=1391),
           scope='Shared ARM, modified MXR. Three-generation traces, simulated DWT at CPI2, fixed ACK and block phases, Mesen 65816. No hardware FPS prediction.',
           verified=load(OUT/'fit01/verified.json'),feedback='Replay final ACK once with the same ARM output. Other credits modeled. Inputs are phase probes, not contiguous sessions.')
    check_board(OUT/'fit01',r)
    for k in ('windows','focus','checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal','samples','scene','poison'):
        r[k]=load(arm/(k+'.json'))
    for key,ref,count in (('scene','prior',2),('samples','previous',5)):
        assert len(r[key])==count
        for name,case in r[key].items():
            assert case['debug']==case['release']
            assert case['debug']['screen']==case[ref]['screen']
            assert case['debug']['reconstructed_mismatches']==(41 if name=='u2940' else 0)
    for name,case in r['cross'].items():
        if name!='scroll':
            for mode in ('debug','release'):assert case[mode]['plan']==case['before']['plan']
    for k in ('windows','poison'):
        for row in r[k].values():
            assert row['debug']==row['release']
            assert [v['digest'] for v in row['debug']]==[v['digest'] for v in row['base' if k=='windows' else 'baseline']]
    timing(r,arm)
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1392.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,OUT/'fit01',out,guide,previous,OUT.parent/'nes-window1380',LAST,prior_board=RTL)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1392.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
