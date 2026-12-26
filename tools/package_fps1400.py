# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1400 import OUT,BASE,LAST,RTL,REPO,sys
from package_fps1388 import check_board,load,finish,json
from statistics import mean
from collections import Counter

pairs='855/151000 1588/133000 851/151000 1585/133000 851/0 855/0 1585/0 1588/0 3320/19000 3338/7000 1470/9000 2873/14000 849/14000 1583/26000 -1470/8500 1470/23000 1470/19000 2873/26000 2910/8000 1825/15000 1827/12000 1862/27500 2110/26000 2319/37320 855/3000 1588/3000 3338/20000 3320/7000'.split()
def source(name,stage,case):
    if name in ('base','bothprefixedgeidle') and case.rsplit('-',1)[0] in [k.replace('/','-') for k in pairs]:
        return OUT.parent/'nes-window1399'/stage/name/case
    return OUT/stage/name/case

def row(name,mode,end,offer):
    case=f'{end}-{offer}-{mode}'+('-dirty' if end==1646 else '')
    path=source(name,'timing',case)
    data=load(path/'row.json')
    data['feedback']=load(path/'receipt.json')
    return data

def timing(r,arm):
    r['memory']=load(arm/'memory.json')
    assert r['memory']==dict(debug=76,release=76)
    assert r['verified']['image_sha256']==load(REPO/'analysis/nes-fps1398.json')['verified']['image_sha256']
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
        group=('25-30' if end==1646 else 'transition' if end in (849,1583) else '13.94-next' if end==855 else '26.13-next' if end==1588 else 'early-control' if end in (851,1585) else '20-25' if abs(end)==1470 else
               '30-40' if end in (1825,1827,1862,2110,2319) else '55+' if end>=3300 else '45-50')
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

def compare_polls(arm):
    # Prior endpoint data are the exact 1398 and 1399 link replays.
    # Re-use the same packet identities, SPI offsets and service model.
    def snapshot(n,case):
        y=load(source(n,'timing',case)/'row.json')
        b=load(source('base','timing',case)/'row.json')
        for field in ('payloads','tile_order','wire'):
            assert b[field]==y[field],(n,case,field)
        d=y['input']
        c=load(source(n,'credit',case)/'result.json')
        return dict(blocks=d['blocks'],before=d['d0_before_d1'],inside=d['d0_between'],
                    d0=d['d0_before_d1']+d['d0_between'],first_read_us=d['first_d1_after_offer_us'],
                    rx_us=d['d1_to_confirm_us'],last_d2_us=y['d2'],
                    e9=y['e9_us'][0],bank=c['tile_return_ms'][-1],preseal=c['preseal'],
                    e0=c['e0'],fixed=y['consumer']['ack_interval_ms'],ack=c['ack_interval_ms'],
                    vb=c['vb'],line=c['line'])
    def roll(arr):
        return dict(n=len(arr),fixed_long=sum(q['fixed']>45 for q in arr),
                    long=sum(q['ack']>45 for q in arr),after246=sum(q['line']>246 for q in arr),
                    **{k:round(mean(q[k] for q in arr),5) for k in arr[0]})
    trials=('base','prefix','edgeidle','bothprefixedgeidle',arm.name)
    trials_by_section={
        'isolation':('855/151000 1588/133000 849/14000 1583/26000 1825/15000 1827/12000 1862/27500 2110/26000 2319/37320 1470/9000 -1470/8500 2873/14000 2910/8000 3338/7000'.split(),trials),
        'phase':('1862/28400 1862/28900 1862/29400 1862/29900 1862/30400 1862/30900 1862/31400 2110/27000 2110/27500 2110/28000 2110/28500 2110/29000 2110/29500 2110/30000'.split(),('base',arm.name))}
    trials_by_section['fine']=('2110/26250 2110/26500 2110/26750 1862/28150 1862/28650 1862/29150 1862/29650'.split(),('base',arm.name))
    result={}
    for section,(keys,names) in trials_by_section.items():
        result[section]={}
        for n in names:
            data={}
            for key in keys:
                for mode in ('debug','release'):
                    case=key.replace('/','-')+'-'+mode
                    data[case]=snapshot(n,case)
            out=result[section][n]=dict(cases=data,overall=roll(list(data.values())))
            if section!='isolation':
                for mode in ('debug','release'):
                    out[mode]=roll([q for k,q in data.items() if k.endswith(mode)])
            else:
                out['middle']=roll([q for k,q in data.items() if k.split('-')[0] in ('1825','1827','1862','2110','2319')])
                for label,f,g in [('13.94','849-14000','855-151000'),('26.13','1583-26000','1588-133000')]:
                    out[label]={m:{k:round(sum(data[x+'-'+m][k] for x in (f,g)),4) for k in ('ack','fixed')}
                                for m in ('debug','release')}
    return result

def package(arm):
    previous=load(REPO/'analysis/nes-fps1398.json')
    hw=load(REPO/'analysis/nes-hardware1398.json')
    r=dict(edition=1400,archives={},hardware1398=hw['hardware1398'],hardware1395=load(REPO/'analysis/nes-hardware1395.json')['hardware1395'],hardware1399=load(REPO/'analysis/nes-hardware1399.json')['hardware1399'],hardware1400=None,
           physical_baseline=hw['focus']['1398'],build=dict(arm=arm.name,board='1397/fit01',baseline=1398),
           scope='1398 baseline, shared ARM, retained 1397 MXR early capture verified separately without applying its gain to ARM timings. Three-generation traces, simulated DWT at CPI2, fixed ACK and block phases, Mesen 65816. No hardware FPS prediction.',
           verified=load(RTL/'verified.json'),feedback='Replay final ACK once with the same ARM output. Other credits modeled. service_replay separately feeds back 65816 head service times once. Inputs are phase probes, not contiguous sessions.')
    check_board(RTL,r)
    r['sender']=load(arm/'sender.json')
    assert len(r['sender'])==6 and sum(v['blocks'] for v in r['sender'].values())==328
    r['burst']=previous['burst']
    r['follow']=load(arm/'follow.json')
    for slot in (6,7):
        assert r['follow'][str(slot)]['frame']==1+r['follow'][str(slot-5)]['frame']
    r['chr_writes']=previous['chr_writes']
    r['service_replay']={}
    r['service_windows']={}
    r['phase']='For offsets 100000+lead, start input at prior SEAL, ACK lead us later. Others retain the 16ms prior barrier and offer named delay after SEAL.'
    for n in ('base',arm.name):
        grid=r['service_replay'][n]={}
        for k in pairs:
            for mode in ('debug','release'):
                case=k.replace('/','-')+'-'+mode
                y=load(source(n,'timing',case)/'row.json')
                x=load(source(n,'credit',case)/'result.json')
                x.update(producer_ms=y['producer_ms'],first_e9_us=y['e9_us'][0],tile_bytes=y['tile_bytes'], wire=y['wire'],d1=y['input'], feedback=load(source(n,'timing',case)/'receipt.json'))
                if k.startswith(('855/','1588/')):
                    assert y['tile_bytes']==416 and sum(q['size'] for q in y['tiles'])==416
                grid[case]=x
        groups={'13.94':['855'],'26.13':['1588'],'23-25':['1470','-1470'],'45-50':['2873','2910'],'55+':['3320','3338'],'30-40':['1825','1827','1862','2110','2319'],'early':['851','1585'],'before':['849','1583']}
        for label,keys in groups.items():
            rows=[x for case,x in grid.items() if case.rsplit('-',2)[0] in keys]
            r['service_windows'][n+'/'+label]=partition(rows)
    counts=[x['acks_per_second'] for x in r['physical_baseline']['ack_runs']]
    r['tail_1398']={'per_second':[x[50:] for x in counts],
                     'windows':{f'{i}-{j}':[sum(x[i:j]) for x in counts] for i,j in
                               [(0,60),(23,25),(45,50),(50,55),(55,56),(56,60),(55,60)]}}
    for key in ('23-25','45-50','55+'):
        before=r['service_windows']['base/'+key]
        after=r['service_windows'][arm.name+'/'+key]
        # Report the secondary 10-us diagnostic separately. A missed diagnostic
        # is visible in the test bundle record and precludes baseline promotion.
        test=r.setdefault('comparison_checks',{})[key]=dict(
            ack_delta_ms=round(after['ack_ms']-before['ack_ms'],6),
            within_10us=after['ack_ms']<=before['ack_ms']+0.01,
            vb_delta=after['vb']-before['vb'])
        assert test['vb_delta']<=0
        if key in ('23-25','45-50'):
            assert test['within_10us']
    r['test_only']=True
    r['all_windows_within_10us']=all(d['within_10us'] for d in r['comparison_checks'].values())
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
    r['poll_trials']=compare_polls(arm)
    timing(r,arm)
    summarize(r,arm)
    tests=r['poll_trials']
    for key in ('d0','rx_us'):
        assert tests['isolation'][arm.name]['middle'][key]<tests['isolation']['base']['middle'][key]
    for key in ('13.94','26.13'):
        for mode in ('debug','release'):
            assert tests['isolation'][arm.name][key][mode]['ack']<tests['isolation']['base'][key][mode]['ack']
    for key in ('long','fixed_long'):
        def count(n):
            return sum(tests[g][n]['overall'][key] for g in ('phase','fine'))
        assert count(arm.name)<count('base')
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1400.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    # Scheduling uses 1398. The ZIP naming and upgrade path follow 1399.
    installed=load(REPO/'analysis/nes-fps1399.json')
    for info in installed['archives'].values():
        assert info['changed']==['firmware.stm'] and info['images']==27
    finish(r,arm,RTL,out,guide,installed,OUT.parent/'nes-window1380',OUT.parent/'nes-window1399')
    for mode,info in r['archives'].items():
        assert info['zip']==f"NES-{r['edition']}-{mode.upper()}-SD-ROOT.zip"

    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1400.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
