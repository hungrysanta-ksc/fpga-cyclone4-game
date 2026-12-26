# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1393 import OUT,BASE,LAST,RTL,REPO,sys
from package_fps1388 import check_board,load,finish,json
from statistics import mean
from collections import Counter

pairs='849/26000 849/36000 1470/19000 1470/23000 1470/25000 1470/27000 1470/29000 -1470/24000 -1470/27000 1862/27500 1862/28000 1862/28500 2110/25500 2110/26000 2110/26500 2319/25000 2319/26000 2319/27000 2319/37320 1583/26000 1583/36000 1470/4000 1470/7000 1470/10000 1470/12000 1470/14000 1470/16000 -1470/10000 -1470/14000 1862/29000 2110/27000 1825/15000 1827/12000 1646/13000 -2970/13000 2873/14000 2910/8000 3000/14000 3338/7000 3320/19000 1470/7500 1470/8000 1470/8500 1470/9000 1470/9500 -1470/7500 -1470/8000 -1470/8500 -1470/9000 -1470/9500 2110/26750 1862/28750 2319/14500 2319/15000 2319/15500'.split()
def row(name,mode,end,offer):
    case=f'{end}-{offer}-{mode}'+('-dirty' if end==1646 else '')
    path=OUT/'timing'/name/case
    data=load(path/'row.json')
    data['feedback']=load(path/'receipt.json')
    return data

def timing(r,arm):
    r['memory']=load(arm/'memory.json')
    assert r['memory']==dict(debug=76,release=76)
    assert r['verified']['image_sha256']==load(REPO/'analysis/nes-fps1392.json')['verified']['image_sha256']
    r['backdrop']=load(arm/'backdrop.json')
    r['capture']={}
    for end in (849,1583):
        for k,blocks in load(OUT/f'bus/u{end}/d1.json').items():
            r['capture'][k]=len(blocks)
    assert r['capture']==dict(u844=19,u849=17,u1579=16,u1583=17)
    r['depth']=load(arm/'depth.json')
    assert r['depth']==dict(total=226,admit=133,over=93)
    assert len(r['poison'])==8
    r['timing']={}
    for pair in pairs:
        end,offer=map(int,pair.split('/'))
        group=('25-30' if end==1646 else 'transition' if end in (849,1583) else '20-25' if abs(end)==1470 else
               '30-40' if end in (1825,1827,1862,2110,2319) else '55+' if end>3300 else '45-50')
        rows=r['timing'].setdefault(group,{})
        for mode in ('debug','release'):
            vals={}
            for name in ('base',arm.name):
                v=row(name,mode,end,offer)
                vals[name]=dict(terminal_us=v['e9_us'][-1],seal_us=v['seal'],wire=v['wire'],
                   commit_to_seal_us=round(v['seal']-v['commit_us'],3),
                   commit_to_e9_us=round(v['e9_us'][0]-v['commit_us'],3),
                   d0=v['input']['d0_before_d1'],rx=v['input'],io=v['io'],digest=v['payloads'],tiles=v['tile_order'],feedback=v['feedback'],
                   **{k:v['consumer'][k] for k in ('line','preseal','vb','ack_interval_ms','seal_head','pub')})
            a,b=vals.values()
            assert all(a[k]==b[k] for k in ('digest','tiles','wire'))
            if b['vb']>a['vb']:print('later',pair,mode)
            rows[f'{end}/{offer}/{mode}']=vals
    for group,rows in r['timing'].items():
        for name in ('base',arm.name):
            rs=[v[name] for v in rows.values()]
            print(group,name,len(rs),sum(x['vb'] for x in rs),sum(x['line']>246 for x in rs),
                  *(round(mean(x[k] for x in rs),4) for k in ('terminal_us','seal_us','ack_interval_ms')))
        for key,(a,b) in ((key,v.values()) for key,v in rows.items()):
            if a['vb']!=b['vb'] or b['line']>246:print(key,a['vb'],b['vb'],b['line'],round(b['ack_interval_ms']-a['ack_interval_ms'],3))
    r['isolated']={}
    for case in '849/26000 1583/26000 1470/10000 -1470/10000 1862/29000 2110/27000 2319/26000 2873/14000 1646/13000'.split():
        end,offer=map(int,case.split('/'))
        values=r['isolated'][case]={}
        for name in dict.fromkeys(('base','pace','arm01','arm02','arm03','arm04','cmp05','arm06',arm.name)):
            key=f'{end}-{offer}-debug'+('-dirty' if end==1646 else '')
            path=OUT/'timing'/name/key/'row.json'
            if not path.exists():continue
            v=load(path)
            values[name]=dict(d0=v['input']['d0_before_d1'],seal_us=v['seal'],vb=v['consumer']['vb'],
                             ack_ms=v['consumer']['ack_interval_ms'],commit_to_seal_us=round(v['seal']-v['commit_us'],3))
    assert sum(pair[arm.name]['d0'] for rows in r['timing'].values() for pair in rows.values()) < sum(pair['base']['d0'] for rows in r['timing'].values() for pair in rows.values())

def summarize(r,arm):
    # Each phase and input history is an individual replay. Do not use
    # this grid as a time distribution or convert it to game FPS.
    r['probes']={}
    for mode in ('debug','release'):
        for group,rows in r['timing'].items():
            probes={k:v for k,v in rows.items() if k.endswith('/'+mode)}
            results=r['probes'][mode+' '+group]={}
            for name in ('base',arm.name):
                data=[v[name] for v in probes.values()]
                results[name]=dict(
                   n=len(data),total_vb=sum(x['vb'] for x in data),
                   vb_hist=dict(Counter(x['vb'] for x in data)),
                   after246=sum(x['line']>246 for x in data),
                   d0=sum(x['d0'] for x in data),
                   final_e0=sum(x['feedback']['e0'] for x in data),
                   total_ack_ms=round(sum(x['ack_interval_ms'] for x in data),4),
                   avg_commit_us=round(mean(x['commit_to_seal_us'] for x in data),3))
            results['changes']=dict(Counter(str(x['base']['vb'])+'->'+str(x[arm.name]['vb']) for x in probes.values()))
            results['slower']=[k for k,x in probes.items() if x['base']['vb']<x[arm.name]['vb']]
            if group in ('20-25','30-40'):
                for metric in ('total_vb','d0','total_ack_ms'):
                    assert results[arm.name][metric]<results['base'][metric],(mode,group,results)
            if group=='transition':
                assert all(x[arm.name]['commit_to_seal_us']<x['base']['commit_to_seal_us'] for x in probes.values())
    r['scope']+=' Includes long-gap and short-gap histories for u1470 and all probed launch offsets, including regressions.'
    r['sources']={'u849':'Archived geometry, refreshed compressed D1', 'u1583':'No-input NMI snapshots, RTL geometry and D1', 'offsets':'Sampled around the two observed pauses, without cycle-exact synchronization.'}

def package(arm):
    previous=load(REPO/'analysis/nes-fps1392.json')
    hw=load(REPO/'analysis/nes-hardware1392.json')
    r=dict(edition=1393,archives={},hardware1392=hw['hardware1392'],hardware1393=None,
           physical_baseline=hw['focus']['1392'],build=dict(arm=arm.name,board='1392/fit01',baseline=1392),
           scope='Shared ARM, unchanged board. Three-generation traces, simulated DWT at CPI2, fixed ACK and block phases, Mesen 65816. No hardware FPS prediction.',
           verified=load(RTL/'verified.json'),feedback='Replay final ACK once with the same ARM output. Other credits modeled. Inputs are phase probes, not contiguous sessions.')
    check_board(RTL,r)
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
    summarize(r,arm)
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1393.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OUT.parent/'nes-window1380',LAST)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1393.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
