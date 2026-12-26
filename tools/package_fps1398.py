# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1398 import OUT,BASE,LAST,RTL,REPO,sys
from package_fps1388 import check_board,load,finish,json
from statistics import mean
from collections import Counter

pairs='849/14000 849/35000 1583/26000 1470/9000 -1470/8500 1470/23000 1470/19000 1825/15000 1827/12000 1862/27500 1862/29000 2110/26000 2319/26000 2319/37320 2873/14000 3338/7000'.split()
tails='855/0 855/10000 855/20000 855/30000 855/45000 855/55000 855/65000 1588/0 1588/10000 1588/20000 1588/30000 1588/45000 1588/55000 1588/65000'.split()
early='855/38361 855/48361 1588/38361 1588/48361'.split()
def row(name,mode,end,offer):
    case=f'{end}-{offer}-{mode}'+('-dirty' if end==1646 else '')
    path=(LAST/'timing/pair' if name=='base' else OUT/'timing'/name)/case
    data=load(path/'row.json')
    data['feedback']=load(path/'receipt.json')
    return data

def timing(r,arm):
    r['memory']=load(arm/'memory.json')
    assert r['memory']==dict(debug=76,release=76)
    assert r['verified']['image_sha256']==load(REPO/'analysis/nes-fps1397.json')['verified']['image_sha256']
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
    previous=load(REPO/'analysis/nes-fps1397.json')
    hw=load(REPO/'analysis/nes-hardware1397.json')
    r=dict(edition=1398,archives={},hardware1397=hw['hardware1397'],hardware1395=load(REPO/'analysis/nes-hardware1395.json')['hardware1395'],hardware1398=None,
           physical_baseline=hw['focus']['1397'],build=dict(arm=arm.name,board='1397/fit01',baseline=1397),
           scope='1397 baseline, shared ARM, retained 1397 MXR early capture verified separately without applying its gain to ARM timings. Three-generation traces, simulated DWT at CPI2, fixed ACK and block phases, Mesen 65816. No hardware FPS prediction.',
           verified=load(RTL/'verified.json'),feedback='Replay final ACK once with the same ARM output. Other credits modeled. service_replay separately feeds back 65816 head service times once. Inputs are phase probes, not contiguous sessions.')
    check_board(RTL,r)
    r['sender']=load(arm/'sender.json')
    assert len(r['sender'])==6 and sum(v['blocks'] for v in r['sender'].values())==328
    r['burst']=previous['burst']
    for label in ('before','after'):
        log=(OUT/'bus'/('lead-'+label+'-vsim.log')).read_text(errors='replace')
        assert log.count('PASS lead1398')==20 and 'Errors: 0' in log
        r['lead-'+label]=[v.strip() for v in log.splitlines() if 'PASS lead1398' in v]
    r['follow']=load(arm/'follow.json')
    for slot in (6,7):
        assert r['follow'][str(slot)]['frame']==1+r['follow'][str(slot-5)]['frame']
    r['service_windows']={}
    r['service_replay']={}
    r['control']='unpair1397 changes only the 1397 map527 predicate. Early sensitivity subtracts 16639 us from late input offers, not an observed hardware gain.'
    for mode in ('debug','release'):
        a=BASE/mode/'link/src'
        b=OUT/'unpair1397'/mode/'link/src'
        for f in a.iterdir():
            if f.suffix not in ('.c','.h','.inc','.S'):continue
            original=f.read_bytes()
            if f.name=='nes_native_sink165.c':
                patched=original.replace(b'(s->plan->bank_history==2 || (s->plan->bank_history && (uint32_t)(mask>>32)))',b's->plan->bank_history==2')
                assert patched!=original
                original=patched
            assert original==(b/f.name).read_bytes(),f
    writes=load(OUT.parent/'nes-window1390/capture/writes.json')
    r['chr_writes']={}
    for start,end in [(846,855),(1580,1588)]:
        counts=[sum(v[0]==i for v in writes) for i in range(start,end+1)]
        assert sum(counts[:3])==4096 and not any(counts[3:])
        r['chr_writes'][str(start)]=counts
    for end in [851,855,1585,1588]:
        log=(OUT/f'bus/u{end}/d1-vsim.log').read_text(errors='replace')
        assert 'PASS input1380' in log and 'Errors: 0' in log
        if end in (851,1585):continue
        data=load(OUT/f'bus/u{end}/d1.json')
        assert len(data)==3 and len(data[f'u{end}'])==17
        r.setdefault('tail_blocks',{})[f'u{end}']=17
    for n in ('unpair1397','base',arm.name):
        grid=r['service_replay'][n]={}
        groups={'13.94-next':[k for k in tails if k.startswith('855/')], '26.13-next':[k for k in tails if k.startswith('1588/')]}
        if n!='unpair1397':
            groups['early']=early
            groups['late']=[k for k in tails if k.endswith(('55000','65000'))]
            groups['23-25']=[k for k in pairs if '1470/' in k]
            groups['30-40']=[k for k in pairs if k.split('/')[0] in ('1825','1827','1862','2110','2319')]
            groups['13.94']=[k for k in pairs if k.startswith('849/')]
        for label,keys in groups.items():
            rows=[]
            for key in keys:
                for mode in ('debug','release'):
                    case=key.replace('/','-')+'-'+mode
                    src=(LAST/'credit/pair' if n=='base' and key in pairs else OUT/'credit'/n)
                    x=load(src/case/'result.json')
                    if key not in pairs:
                        b=load(OUT/'timing/base'/case/'row.json')
                        c=load(OUT/'timing'/n/case/'row.json')
                        for field in ('payloads','tile_order','wire'):
                            assert b[field]==c[field],(case,field)
                        assert c['tile_bytes']==416 and sum(q['size'] for q in c['tiles'])==416
                        x['tile_bytes']=c['tile_bytes']
                        x['tile_chunks']=[q['size'] for q in c['tiles']]
                        if n!='unpair1397':
                            x['feedback']=load(OUT/'timing'/n/case/'receipt.json')
                    grid[case]=x
                    rows.append(x)
            r['service_windows'][n+'/'+label]=partition(rows)
    for n in ('base',arm.name):
        grid=r['service_replay'][n]
        delta=[]
        for k in early:
            end,offset=k.split('/')
            for mode in ('debug','release'):
                a=grid[f'{end}-{offset}-{mode}']
                b=grid[f'{end}-{int(offset)+16639}-{mode}']
                delta.append(dict(case=k+'/'+mode,vb=b['vb']-a['vb'],
                    tile_ms=b['tile_return_ms'][-1]-a['tile_return_ms'][-1],
                    ack_ms=b['ack_interval_ms']-a['ack_interval_ms']))
        r.setdefault('sensitivity',{})[n]=delta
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
    guide=(REPO/'docs/nes-fps1398.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OUT.parent/'nes-window1380',LAST)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1398.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
