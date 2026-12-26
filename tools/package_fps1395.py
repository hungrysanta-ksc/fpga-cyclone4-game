# SPDX-License-Identifier: MIT
"""Gate the common ARM update and recheck the existing 27-image set."""
from prepare_fps1395 import OUT,BASE,LAST,RTL,REPO,sys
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
    assert r['verified']['image_sha256']==load(REPO/'analysis/nes-fps1394.json')['verified']['image_sha256']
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
            if a['digest']!=b['digest']:
                assert f'{end}-{offer}-{mode}' in r['proof'],(pair,mode)
                assert b['wire']-a['wire'] in (0,396)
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
    r['ablation']={}
    for group in ('1470','2319'):
        for mode in ('debug','release'):
            for n in ('base','on','off','literal','first','pump'):
                data=[load(OUT/'timing'/n/(pair.replace('/','-')+'-'+mode)/'row.json') for pair in pairs if pair.lstrip('-').startswith(group+'/')]
                cs=[v['consumer'] for v in data]
                r['ablation'][group+'/'+mode+'/'+n]=dict(
                    count=len(cs),vblank=sum(c['vb'] for c in cs),after246=sum(c['line']>246 for c in cs),
                    e0=sum(v['io']['0xe0'][0] for v in data),e8=sum(v['io']['0xe8'][0] for v in data),
                    last_tile_ms=mean(v['tile_return_ms'][-1] for v in data),
                    first_dma_ms=mean(c['dma'][0][0] for c in cs),
                    seal_to_ack_ms=mean(c['ack_interval_ms']-c['seal_head'] for c in cs),
                    ack_ms=mean(c['ack_interval_ms'] for c in cs))
    for case in '849/26000 1583/26000 1470/10000 -1470/10000 1862/29000 2110/27000 2319/26000 2873/14000 1646/13000'.split():
        end,offer=map(int,case.split('/'))
        values=r['isolated'][case]={}
        for name in dict.fromkeys(('base','on','off','pair','both','literal','first','pump',arm.name)):
            key=f'{end}-{offer}-debug'+('-dirty' if end==1646 else '')
            path=OUT/'timing'/name/key/'row.json'
            if not path.exists():continue
            v=load(path)
            values[name]=dict(e8=v['io'].get('0xe8',[0])[0],input_us=v['input']['d1_to_confirm_us'],d0=v['input']['d0_before_d1'],seal_us=v['seal'],vb=v['consumer']['vb'],
                             ack_ms=v['consumer']['ack_interval_ms'],commit_to_seal_us=round(v['seal']-v['commit_us'],3))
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
            for name in ('base',arm.name):
                rows_for_link=[v[name] for v in probes.values()]
                results[name].update(e8=sum(x['io'].get('0xe8',[0])[0] for x in rows_for_link),
                    input_us=round(mean(x['rx']['d1_to_confirm_us'] for x in rows_for_link),3))
            if group=='20-25':
                for metric in ('e8','input_us'):
                    assert results[arm.name][metric]<results['base'][metric],(mode,group,results)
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

def package(arm):
    previous=load(REPO/'analysis/nes-fps1394.json')
    hw=load(REPO/'analysis/nes-hardware1394.json')
    r=dict(edition=1395,archives={},hardware1394=hw['hardware1394'],hardware1395=None,
           physical_baseline=hw['focus']['1394'],build=dict(arm=arm.name,board='1394/fit01',baseline=1393),
           scope='1393 baseline, shared ARM, unchanged 1394 MXR image. Three-generation traces, simulated DWT at CPI2, fixed ACK and block phases, Mesen 65816. No hardware FPS prediction.',
           verified=load(RTL/'verified.json'),feedback='Replay final ACK once with the same ARM output. Other credits modeled. Inputs are phase probes, not contiguous sessions.')
    check_board(RTL,r)
    r['sender']=load(arm/'sender.json')
    assert len(r['sender'])==6 and sum(v['blocks'] for v in r['sender'].values())==328
    r['burst']=previous['burst']
    r['prior_blocked']=previous['prior_blocked']
    r['hardware_reference']=hw['focus']['1393']
    r['service_replay']={}
    for n in dict.fromkeys(['base','on','off','literal',arm.name]):
        tests={p.parent.name:load(p) for p in (OUT/'credit'/n).glob('*/result.json')}
        expected={f'2319-{delay}-{mode}' for delay in range(16000,25000,1000) for mode in ('debug','release')}
        if n in ('base',arm.name):assert expected<=tests.keys()
        assert len(tests.keys()-expected)>=26,(n,len(tests))
        r['service_replay'][n]=tests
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
    r['proof']=load(arm/'proof.json')
    timing(r,arm)
    summarize(r,arm)
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1395.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,RTL,out,guide,previous,OUT.parent/'nes-window1380',LAST)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1395.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
