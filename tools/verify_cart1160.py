"""Summarize only verified pre-integration checks. Never package a board here."""
from prepare_cart1160 import OUT,PRIOR,RAM,Path
from package_cart1104 import timing
from hashlib import sha256
from check_cart1102 import Machine, fat16, classify
from zlib import crc32
import re,json,csv

def inventory():
    m=[Machine(t/mode/'link/src',fat16()) for t in (PRIOR,OUT) for mode in ('debug','release')]
    changed={}
    total=0
    for folder in ('test','nes2','nes3','nes4','nes5','nes6','fixed1'):
        for p in (Path.home()/'Downloads'/folder).glob('*.nes'):
            d=p.read_bytes()
            a,b,c,e=[classify(cpu,d[:16],len(d)) for cpu in m]
            assert a==b and c==e
            total+=1
            if a!=c:
                assert not a
                changed[f'{crc32(d):08x}']=c
    assert changed=={'bc1f179e':185,'f9970613':184}
    return dict(headers=total,changed=changed)

def report(tag,suffix):
    src=OUT/tag
    fit=OUT/f'fit-{tag}{suffix}'
    for p in src.rglob('*'):
        if p.is_file():
            assert p.read_bytes()==(fit/'inputs'/p.relative_to(src)).read_bytes(),p
    stages={}
    for name in ('reply1160','map1160','walker1160','shadow1160','epoch1160'):
        t=(OUT/f'{tag}-{name}-vsim.log').read_text(errors='replace')
        assert '# Errors: 0,' in t and '** Fatal' not in t
        stages[name]=' '.join(re.search(r'# PASS (.+)',t)[1].split())
    assert 'physical readback' in stages['walker1160'] and 'ExRAM=1024' in stages['walker1160']
    assert '256 pages' in stages['map1160']
    links={}
    for mode in ('debug','release'):
        r=json.loads((OUT/f'{tag}-{mode}.json').read_text())
        assert r['state']==33505*8+RAM[tag] and r['battery']==RAM[tag]
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(fw)==r['flash'] and int.from_bytes(fw[12:16],'little')==int(r['crc32'],16)
        links[mode]=r
    route=json.loads((OUT/f'{tag}-route.json').read_text())
    assert route['menu_released'] and route['stage_blocks']==2048 and not route['sd_writes']
    import struct
    ports=list(struct.iter_unpack('<HHB',(OUT/(tag+'.ports')).read_bytes()))
    assert {v for f,a,v in ports if a==0x5104}=={2}
    ex=[a for f,a,v in ports if 0x5c00<=a<=0x5fff]
    assert ex
    result=dict(exram=dict(mode=2,distinct_addresses=len(set(ex)),writes=len(ex)),rtl=stages,arm_fat=links,arm_loader_blocks=route['stage_blocks'],fit=fit.name)
    key=tag+'30'
    log=(OUT/(key+'-vsim.log')).read_text(errors='replace')
    first=re.search(r'^# SCENE first instruction=(\w+)',log,re.M)
    failure=re.search(r'^# \*\* Fatal: (.*)',log,re.M)
    assert first
    result['split_events']=[s[2:] for s in log.splitlines() if s.startswith('# SPLIT ')][:15]
    result['scene']=dict(frame=1800,first=first[1],failure=' '.join(failure[1].split()) if failure else None,
                         roundtrip='# PASS SAVE STOP cold LOAD' in log and not failure)
    boot=(OUT/f'boot-{tag}-vsim.log').read_text(errors='replace')
    assert 'PASS 1153 debug and fast boot' in boot and '# Errors: 0,' in boot
    result['boot']=dict(debug=True,fast=True,stop_restart=True)
    fit_text=(fit/'fit.log').read_text(errors='replace')
    if 'Fitter was successful' not in fit_text:
        result['failure']=re.search(r'^Error \(\d+\): ([^\n]+)',fit_text,re.M)[1]
        return result
    summary=(fit/'board.sta.summary').read_text()
    slack=[float(x) for x in re.findall(r'Slack : (-?[\d.]+)',summary)]
    assert len(slack)==57
    usage=(fit/'board.fit.rpt').read_text(errors='replace')
    def count(key):
        return int(re.search(r'; '+re.escape(key)+r'\s*;\s*([\d,]+)',usage)[1].replace(',',''))
    if min(slack)<0:
        result['area']=dict(LE=int(re.search(r'Total logic elements : ([\d,]+)',(fit/'board.fit.summary').read_text())[1].replace(',','')),
                            LAB=count('Total LABs:  partially or completely used'),M9K=count('M9Ks'))
        result['failure']=dict(min_slack_ns=min(slack),violations=sum(x<0 for x in slack))
        return result
    b=timing(fit)
    with (fit/'sram.tsv').open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    corners=sorted({r['corner'] for r in rows})
    assert len(corners)==3
    for c in corners:
        outputs={r['to'] for r in rows if r['corner']==c and r['group']=='output'}
        assert all(f'RAM_ADDR[{i}]' in outputs for i in range(19))
        assert {(r['group'],r['check']) for r in rows if r['corner']==c}=={
            ('input','setup'),('input','hold'),('output','setup'),('output','hold')}
    b.update(sram_corners=corners,rbf_sha256=sha256((fit/'board.rbf').read_bytes()).hexdigest())
    result['quartus']=b
    return result

def summary():
    results={t:report(t,s) for t,s in [('gaiden','H'),('z2','I')]}
    menu={}
    for name in ['load','resume','exit','turbo']:
        text=(OUT/f'menu-{name}.log').read_text(errors='replace')
        menu[name]=re.search(r'PASS (.+)',text)[1]
    data=dict(edition=1160,inventory=inventory(),hardware_confirmed_1159='Jesus play and save',boards=results,
              menu=menu,gameplay_roundtrip=False,sd_archives=[])
    data['gameplay_roundtrip']=all(r['scene']['roundtrip'] for r in results.values())
    return data

if __name__=='__main__':
    data=summary()
    results=data['boards']
    (Path(__file__).resolve().parents[1]/'analysis/nes-cart1160.json').write_bytes((json.dumps(data,indent=2)+'\n').encode())
    print({tag:r.get('failure') or r['quartus']['min_slack_ns'] for tag,r in results.items()})
