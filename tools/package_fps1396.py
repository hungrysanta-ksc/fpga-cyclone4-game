# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1396 import OUT,BASE,LAST,RTL,REPO,sys
from package_fps1388 import check_board,load,finish,json
from statistics import mean
from collections import Counter

pairs='849/26000 849/36000 1470/19000 1470/23000 1470/25000 1470/27000 1470/29000 -1470/24000 -1470/27000 1862/27500 1862/28000 1862/28500 2110/25500 2110/26000 2110/26500 2319/25000 2319/26000 2319/27000 2319/37320 1583/26000 1583/36000 1470/4000 1470/7000 1470/10000 1470/12000 1470/14000 1470/16000 -1470/10000 -1470/14000 1862/29000 2110/27000 1825/15000 1827/12000 1646/13000 -2970/13000 2873/14000 2910/8000 3000/14000 3338/7000 3320/19000 1470/7500 1470/8000 1470/8500 1470/9000 1470/9500 -1470/7500 -1470/8000 -1470/8500 -1470/9000 -1470/9500 2110/26750 1862/28750 2319/14500 2319/15000 2319/15500 849/8000 849/14000 849/20000 849/23000 849/25000 849/27000 849/28000 849/29000 849/30000 849/31000 849/32000 849/33000 849/34000 849/35000 2319/21000 2319/22000 2319/23000'.split()
def row(name,mode,end,offer):
    case=f'{end}-{offer}-{mode}'+('-dirty' if end==1646 else '')
    path=OUT/'timing'/name/case
    data=load(path/'row.json')
    data['feedback']=load(path/'receipt.json')
    return data

def timing(r,arm):
    r['memory']=load(arm/'memory.json')
    assert r['memory']==dict(debug=76,release=76)
    assert r['verified']['image_sha256']==load(REPO/'analysis/nes-fps1395.json')['verified']['image_sha256']
    r['backdrop']=load(arm/'backdrop.json')
    r['capture']={}
    for end in (849,1583):
        for k,blocks in load(LAST.parent/'nes-window1393'/f'bus/u{end}/d1.json').items():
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
                vals[name]=dict(tile_return_ms=v['tile_return_ms'],first_dma_ms=v['consumer']['dma'][0][0],terminal_us=v['e9_us'][-1],seal_us=v['seal'],wire=v['wire'],
                   commit_to_seal_us=round(v['seal']-v['commit_us'],3),
                   commit_to_e9_us=round(v['e9_us'][0]-v['commit_us'],3),
                   d0=v['input']['d0_before_d1'],rx=v['input'],io=v['io'],digest=v['payloads'],tiles=v['tile_order'],feedback=v['feedback'],
                   map_dma=[d[4] for d in v['consumer']['dma'] if d[3]==24 and d[5]>=20480],
                   seal_to_ack_ms=round(v['consumer']['ack_interval_ms']-v['consumer']['seal_head'],4),
                   **{k:v['consumer'][k] for k in ('line','preseal','vb','ack_interval_ms','seal_head','pub')})
            a,b=vals.values()
            assert a['tiles']==b['tiles'],(pair,mode)
            assert a['digest']==b['digest'] and a['wire']==b['wire'],(pair,mode)
            if b['vb']>a['vb']:print('later',pair,mode)
            rows[f'{end}/{offer}/{mode}']=vals
    for group,rows in r['timing'].items():
        for name in ('base',arm.name):
            rs=[v[name] for v in rows.values()]
            print(group,name,len(rs),sum(x['vb'] for x in rs),sum(x['line']>246 for x in rs),
                  *(round(mean(x[k] for x in rs),4) for k in ('terminal_us','seal_us','ack_interval_ms')))
        for key,(a,b) in ((key,v.values()) for key,v in rows.items()):
            if a['vb']!=b['vb'] or b['line']>246:print(key,a['vb'],b['vb'],b['line'],round(b['ack_interval_ms']-a['ack_interval_ms'],3))

    r['e0_controls']={}
    for mode in ('debug','release'):
        for n in dict.fromkeys(('base','queue','final','dual',arm.name)):
            data=[row(n,mode,*map(int,k.split('/'))) for k in '1825/15000 1827/12000 1862/27500 1862/28500 1862/29000 2110/25500 2110/26000 2110/26500 2110/27000 2319/21000 2319/22000 2319/23000 2319/26000 2319/37320'.split()]
            r['e0_controls'][mode+'/'+n]=dict(count=len(data),
                queue=sum(x['feedback']['queue'] for x in data),
                display=sum(x['feedback']['display'] for x in data),
                observe_us=mean(x['feedback']['observe_us'] for x in data),
                vb=sum(x['consumer']['vb'] for x in data))
    r['trial_comparison']={}
    for name in dict.fromkeys(('base','batch','wide','lead','follow2','follow3','long','dual','flow','stride',arm.name)):
        for group in ('849','1470','mid'):
            probes=[k for k in '849/26000 849/35000 849/36000 849/28000 849/14000 849/20000 849/29000 849/31000 849/34000 849/33000 849/25000 1862/27500 2110/26000 2319/26000 1470/9000 -1470/14000 1470/23000'.split() if (k.lstrip('-').split('/')[0] if '849' in k or '1470' in k else 'mid')==group]
            samples=[load(OUT/'timing'/name/(k.replace('/','-')+'-'+m)/'row.json') for k in probes for m in ('debug','release')]
            r['trial_comparison'][group+'/'+name]=dict(n=len(samples),total_vb=sum(q['consumer']['vb'] for q in samples),
                late=sum(q['consumer']['line']>246 for q in samples),
                final_tile_return_ms=mean(q['tile_return_ms'][-1] for q in samples),
                first_request_us=mean(q['e9_us'][0] for q in samples),
                seal_to_ack_ms=mean(q['consumer']['ack_interval_ms']-q['consumer']['seal_head'] for q in samples))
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
                   queue_e0=sum(x['feedback']['queue'] for x in data),
                   final_e0=sum(x['feedback']['display'] for x in data),
                   total_ack_ms=round(sum(x['ack_interval_ms'] for x in data),4),
                   avg_commit_us=round(mean(x['commit_to_seal_us'] for x in data),3))
            results['changes']=dict(Counter(str(x['base']['vb'])+'->'+str(x[arm.name]['vb']) for x in probes.values()))
            results['slower']=[k for k,x in probes.items() if x['base']['vb']<x[arm.name]['vb']]
            for name in ('base',arm.name):
                rows_for_link=[v[name] for v in probes.values()]
                results[name].update(e8=sum(x['io'].get('0xe8',[0])[0] for x in rows_for_link),
                    input_us=round(mean(x['rx']['d1_to_confirm_us'] for x in rows_for_link),3))
            if group=='transition':
                subset=[x for k,x in probes.items() if k.startswith('849/')]
                for name in ('base',arm.name):
                    rows849=[x[name] for x in subset]
                    r.setdefault('u849',{}).setdefault(mode,{})[name]=dict(n=len(rows849),
                        final_map=dict(Counter(x['map_dma'][-1] for x in rows849)),
                        total_vb=sum(x['vb'] for x in rows849),
                        after246=sum(x['line']>246 for x in rows849),
                        seal_to_ack_ms=round(mean(x['seal_to_ack_ms'] for x in rows849),4),
                        ack_ms=round(sum(x['ack_interval_ms'] for x in rows849),4))
    r['scope']+=' Includes long-gap and short-gap histories for u1470 and all probed launch offsets, including regressions.'
    r['sources']={'u849':'1393 geometry and compressed D1', 'u1583':'1393 no-input NMI snapshots, RTL geometry and D1', 'offsets':'Sampled around the two observed pauses, without cycle-exact synchronization.'}

def partition(rows):
    """Keep setup and inter-DMA waiting separate from actual DMA."""
    def post(x):
        return [d for d in x['dma'] if d[0] >= x['seal_head']]

    def avg(fn):
        return round(mean(fn(x) for x in rows), 5)

    for x in rows:
        assert post(x)
        assert sum(d[4] for d in x['dma'] if d[0] < x['seal_head']) == x['preseal']
    return dict(
        n=len(rows),
        preseal_bytes=avg(lambda x: x['preseal']),
        tile_ms=avg(lambda x: x['tile_return_ms'][-1]),
        residual_bytes=avg(lambda x: sum(d[4] for d in post(x))),
        head_to_first_ms=avg(lambda x: post(x)[0][0] - x['seal_head']),
        dma_ms=avg(lambda x: sum(d[1]-d[0] for d in post(x))),
        between_ms=avg(lambda x: sum(b[0]-a[1] for a,b in zip(post(x),post(x)[1:]))),
        long_breaks=avg(lambda x: sum(b[0]-a[1]>10 for a,b in zip(post(x),post(x)[1:]))),
        tail_ms=avg(lambda x: x['ack_interval_ms'] - post(x)[-1][1]),
        seal_to_ack_ms=avg(lambda x: x['ack_interval_ms'] - x['seal_head']),
        ack_ms=avg(lambda x: x['ack_interval_ms']),
        vb=sum(x['vb'] for x in rows),
        after246=sum(x['line']>246 for x in rows),
        queue=sum(x['e0'] for x in rows))

def package(arm):
    previous=load(REPO/'analysis/nes-fps1395.json')
    hw=load(REPO/'analysis/nes-hardware1395.json')
    r=dict(edition=1396,archives={},hardware1395=hw['hardware1395'],hardware1396=None,
           physical_baseline=hw['focus']['1395'],build=dict(arm=arm.name,board='1394/fit01',baseline=1395),
           scope='1395 baseline, shared ARM, unchanged 1394 MXR image. Three-generation traces, simulated DWT at CPI2, fixed ACK and block phases, Mesen 65816. No hardware FPS prediction.',
           verified=load(RTL/'verified.json'),feedback='Replay final ACK once with the same ARM output. Other credits modeled. service_replay separately feeds back 65816 head service times once. Inputs are phase probes, not contiguous sessions.')
    check_board(RTL,r)
    r['sender']=load(arm/'sender.json')
    assert len(r['sender'])==6 and sum(v['blocks'] for v in r['sender'].values())==328
    r['burst']=previous['burst']
    r['prior_blocked']=previous['prior_blocked']
    r['service_replay']={}
    for n in dict.fromkeys(('base','dual','guard',arm.name)):
        keys=[k.replace('/','-')+'-'+m for k in '849/26000 849/35000 849/36000 1470/9000 -1470/14000 1470/23000 1862/27500 2110/26000 2319/26000 1825/15000 1827/12000 1862/28500 1862/29000 2110/25500 2110/26500 2110/27000 2319/21000 2319/22000 2319/23000 2319/37320'.split() for m in ('debug','release')]
        r['service_replay'][n]={k:load(OUT/'credit'/n/k/'result.json') for k in keys}
    r['extra_service']={}
    for pair in pairs:
        if abs(int(pair.split('/')[0])) not in (849,1470):
            continue
        for mode in ('debug','release'):
            key=pair.replace('/','-')+'-'+mode
            if key not in r['service_replay'][arm.name]:
                r['extra_service'][key]={n:load(OUT/'credit'/n/key/'result.json') for n in ('base',arm.name)}
    assert len(r['extra_service'])==70
    r['service_windows']={}
    for name in ('base',arm.name):
        grid=dict(r['service_replay'][name])
        grid.update({k:v[name] for k,v in r['extra_service'].items()})
        for label,end in [('13.94',849),('23-25',1470),('30-40',None)]:
            subset=[v for k,v in grid.items() if (int(k.lstrip('-').split('-')[0])==end if end else '1470' not in k and not k.startswith('849-'))]
            assert len(subset)=={849:32,1470:50,None:28}[end]
            r['service_windows'][name+'/'+label]=partition(subset)
    # Keep the complete shared subset for rejected alternatives, too.
    r['service_trials']={}
    for n in ('base','flow','stride',arm.name):
        data=[load(OUT/'credit'/n/(k.replace('/','-')+'-'+m)/'result.json')
              for k in '849/26000 849/35000 849/36000 849/28000 849/14000 849/20000 849/29000 849/31000 849/34000 849/33000 849/25000 1862/27500 2110/26000 2319/26000 1470/9000 -1470/14000 1470/23000'.split() if k.startswith('849/')
              for m in ('debug','release')]
        r['service_trials'][n]=partition(data)
    r['instrumentation']='Bin word 15 counts validated E0 with SEAL last and used <= 1, including the complete receipt. Word 8 retains all E0 bytes. Word 14 unused on selected link. Service replay e0 counts pre-SEAL polls only.'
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
    guide=(REPO/'docs/nes-fps1396.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OUT.parent/'nes-window1380',LAST)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1396.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
