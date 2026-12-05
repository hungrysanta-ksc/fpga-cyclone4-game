"""Only replace firmware in 1111. Require the exact fitted wide board and a fresh in-game save."""
import json,struct,zipfile
from PIL import Image
from prepare_cart1112 import OUT,ROOT,BASE,PRIOR,ARGS,CARTS,GAMES
from test_cart1112 import scene
from package_cart1104 import passed,timing,digest,decode,archives
from check_cart1102 import reload,menu_ids
from plan_cart1106 import fields,execute

def picture():
    image=Image.open(OUT/'following/dream.png').convert('RGB')
    palette={15:0,0:0x666666,16:0xadadad,32:0xfffeff,48:0xfffeff,
             2:0x1412a7,18:0x4240ff,5:0x6e0040,21:0xb71e7b,37:0xfe6ecc,
             38:0xfe8170,54:0xfeccc5}
    n=0
    mismatches=[]
    for sample in (OUT/'dream-pins.txt').read_bytes().splitlines():
        _,_,line,dot,color=sample.split()
        x,y=int(dot,16)-2,int(line,16)
        if 8<=y<232 and 0<=x<256:
            assert (y-8)*256+x==n
            v=int.from_bytes(bytes(image.getpixel((x,y))),'big')
            if palette.get(int(color,16))!=v:mismatches.append((x,y,color,hex(v)))
            n+=1
    assert n==57344 and not mismatches,(len(mismatches),mismatches[:6])
    return n

def registers(key):
    from collections import Counter
    raw=(OUT/'reference'/(key+'.trace')).read_bytes().rsplit(b'HISTORY',1)[1].split(b'\x89PNG')[0]
    writes=list(struct.iter_unpack('<HHB',raw))
    def values(reg):
        return dict(Counter(f'{v:02x}' for _,a,v in writes if a==reg))
    return dict(nt_map=values(0x5105),chr_high=values(0x5130),work_bank=values(0x5113),
                irq=values(0x5204),exram=sum(a>=0x5c00 for _,a,v in writes),
                nonzero_exram=sum(a>=0x5c00 and v!=0 for _,a,v in writes))

def verify():
    assert (OUT/'dream.trace').read_bytes().startswith(b'5400 ')
    assert (OUT/'following/dream.trace').read_bytes().startswith(b'5401 ')
    trace=passed('dream','PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
    assert len([s for s in trace if 'visible pixels=61440' in s])==3
    assert 'SAVE gameplay words=2785' in trace
    spi=passed('dream-checkpoint','PASS cart SPI 2785 words each way',OUT)
    replay=passed('replay-1112-dream','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields('dream',OUT=OUT,edition=1112)
    plans={m:execute(OUT,m,'dream',parts,CARTS=CARTS,GAMES=GAMES) for m in ('debug','release')}
    assert plans['debug']==plans['release'] and plans['debug']['valid']==1 and plans['debug']['plans']
    survey={k:registers(k) for k in ('dream','castle')}
    assert set(survey['dream']['chr_high'])=={'00','01','03'}
    assert survey['dream']['work_bank']=={'00':2} and not survey['dream']['exram']
    assert 'e4' in survey['castle']['nt_map'] and survey['castle']['exram']
    data=(OUT/'scanlines/castle.trace').read_bytes().rsplit(b'HISTORY',1)[1].split(b'\x89PNG')[0]
    transitions=[(f,s-1,v) for f,s,dot,v in struct.iter_unpack('<HHHB',data)]
    assert sorted(transitions)==[(f,s,v) for f in range(2350,2400) for s,v in [(47,0x44),(241,0xe4)]]
    survey['castle']['nt_switches_per_frame_2350_2399']={'47':'44','241':'e4'}
    return trace,spi,dict(replay=replay,planner=plans,reference_pixels=picture(),mesen_writes=survey)

def package():
    prior=json.loads((ROOT/'analysis/nes-cart1111.json').read_bytes())
    route=BASE/'fit01'
    for f in (OUT/'ex5w').rglob('*'):
        if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(OUT/'ex5w')).read_bytes()
    b=timing(route)
    with zipfile.ZipFile(PRIOR/prior['archives']['release']['zip']) as z:
        image=z.read('sd2snes/nes-ex5w.bi3')
    assert decode(image)==(route/'board.rbf').read_bytes()
    assert all(digest(image)==a['files']['nes-ex5w.bi3'] for a in prior['archives'].values())
    assert '# PASS ExROM 00180000 write, readback, bank fault, retained restart, STOP' in (BASE/'loader.log').read_text(errors='replace')
    b.update(reused_fit='1097/fit01',board_sha256=digest(image))
    trace,spi,display=verify()
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in prior['archives']}
    arm=json.loads((OUT/'arm.json').read_bytes())
    assert arm['dream']['menu']['menu_released'] and arm['dream']['menu']['stage_blocks']==3072
    assert arm['dream']['debug']==arm['dream']['release']==22280
    data=(OUT/'dream-gameplay.bin').read_bytes()
    assert len(data)==22280 and data!=scene('dream')
    trial=dict(game='dream',rom_crc32='9f0e59b5',scene='New game, castle interior at NMI 5400',
               continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
               compared_pixels=61440,cpu_fetches=64,trace=trace,spi=spi,firmware=fw,board_sha256=digest(image),
               reloaded={m:reload('dream',m,data,**ARGS) for m in fw})
    menu={k:next(l for l in (OUT/f'menu-{k}.log').read_text(errors='replace').splitlines()
                 if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    audit=[]
    for source,file in [('test','audit.json'),('nes2','audit-nes2.json')]:
        audit.extend(dict(r,source=source) for r in json.loads((OUT/file).read_bytes()))
    assert [r['crc32'] for r in audit if r['header_id']!=r['prior_id']]==['9f0e59b5']
    assert len({r['crc32'] for r in audit if r['result']=='loader_pass'})==56
    report=dict(edition=1112,baseline=1111,archives={},arm=arm,boards={'ex5w':b},menu=menu,inventory=audit,
                gameplay_roundtrips=[trial],display=display,reference_only=prior['reference_only'],
                menu_board_ids={mode:menu_ids(mode,OUT,0x9c) for mode in fw},
                scope='Gameplay NMI seeded RTL, SPI, ARM SD and SNES menu separately. Inventory is loader coverage.')
    archives(report,PRIOR,OUT,prior,{},'nes-cart1112')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert old.keys()==item['files'].keys()
        assert {n for n in old if old[n]!=item['files'][n]}=={'firmware.stm'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in old)
    (ROOT/'analysis/nes-cart1112.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':package()
