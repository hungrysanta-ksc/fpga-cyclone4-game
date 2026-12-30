# SPDX-License-Identifier: MIT
"""Replay captured slot scenes through the linked ARM and feed the SNES receiver tests.

Run the capture steps documented in scenes1458, then
    python -Bu tools/scenes1458cpu.py cat active5 catfield catrun1 catrun2 catrun3 catrun4 catnmi a b castle latest akuma
    python -Bu tools/scenes1458cpu.py --aligned
    python -Bu tools/scenes1458cpu.py --sequence
    python -Bu tools/scenes1458cpu.py --summary

Each input pose is repeated across three generations, including reuse of
the first bank. The 65816 receiver and its physical-fault model are outside
this test. See receiver1458_slots for the digital PPU fault controls.
"""
import hashlib,json,sys,struct
from unittest.mock import patch
import lag_recv1456 as check
from scenes1458 import P,OUT,GAME
from scenes_fps1433 import capture,raw_control,upload,FALLBACK
from nes_library1458 import save
import scenes_fps1433
from plan_cart1106 import fields


def slot(key):
    return save(0x7cc9c669,1,{'a':5,'b':4}[key]).read_bytes()[36:]


BOARDS={'cat':0x98,'castle':0x9c,'akuma':0x8d}
CASES=('cat','active5','catfield','catrun1','catrun2','catrun3','catrun4','catnmi','a','b','castle','latest','akuma')
def frame(game,key):
    if game=='castle' and key!='latest':
        if key in ('a','b'):slot(key)
        from scenes1458castle import GAME as castle
        with patch.dict(FALLBACK,{'a':2}),patch.object(scenes_fps1433,'rom',return_value=castle):
            return capture(1360,2,key,0x9c)
    if game=='akuma':
        from scenes1458akuma import GAME as rom,load
        load()
        edition=1458
    elif game=='castle':
        from scenes1458castle import GAME as rom,load
        load()
        edition=1360
    else:
        assert game=='cat'
        rom=GAME
        edition=1322
    log=(OUT/f'replay-{edition}-{key}-vsim.log').read_text(errors='replace')
    assert '# PASS replay ' in log and 'valid=1' in log
    parts=fields(key,OUT=OUT,edition=edition)
    pixels=bytearray()
    for _,_,y,x,color in map(bytes.split,(OUT/f'{key}-pins.txt').read_bytes().splitlines()):
        y,x=int(y,16)-8,int(x,16)-2
        if 0<=y<224 and 0<=x<256:
            assert len(pixels)==y*256+x
            pixels.append(int(color,16))
    assert len(pixels)==256*224
    return parts,rom.read_bytes()[16+262144:],bytes(pixels)


def linked(arm,mode,game,key,scene,frames=None):
    cpu=check.rx.cpu
    video=cpu.video
    board=BOARDS[game]
    m=cpu.Trial(arm,mode,cpu.layout(arm,mode))
    if frames is None:frames=[scene]*3
    m.restart([video.blocks(parts,generation=i,wide=game=='castle') for i,(parts,pattern,pixels) in enumerate(frames,1)])
    m.uc.mem_write(m.symbols['nes_board_id'],bytes([board]))
    m.peer.delay=2
    v=m.layout['nes_native_video165']
    banks=[({},bytearray(4096)) for _ in range(2)]
    oam,cgram=bytearray([255])*544,bytearray([255])*512
    output,lines=[],[]
    digest=hashlib.sha256()
    for i,(parts,pattern,pixels) in enumerate(frames):
        start=len(m.trace)
        assert m.play_frame(i+1) and m.peer.sent==m.peer.retired
        trace=m.trace[start:]
        bank=banks[i%2]
        scroll=upload(trace,bank,oam,cgram,pattern)
        for name,data in (('map',bank[1]),('cgram',cgram),('oam',oam)):
            assert m.uc.mem_read(video.V+v[name],len(data))==data,(key,i,name)
        if i==0 and parts[7]:
            raw_control(arm,mode,key,board,parts,pattern,pixels,bank[1])
        if not parts[7]:
            count=cpu.words(m,video.V+v['objects'],1)
            assert cpu.picture(parts,bank,scroll,oam,count)==pixels
        digest.update(pixels)
        digest.update(cgram)
        for q in trace:
            if q[0]!=225:continue
            data=q[1:-2]
            bulk=b''
            if data[0]==7:
                off,_,n=struct.unpack_from('<3H',data,10)
                kind=data[1]
                step=16<<kind
                for index in range(off//step,(off+n)//step):
                    tile=bank[0][kind,index]
                    bulk+=bytes(tile[y] for x in range(8) for y in (x,x+8))+bytes(16*kind)
                assert len(bulk)==n
            lines.append(f'{data.hex()} {bulk.hex()}\n')
        output.append((bytes(bank[1]),bytes(scroll[:1121]),bytes(oam)))
    return ''.join(lines).encode(),output,digest.hexdigest()

def inputs(arm,game,key):
    scene=frame(game,key)
    print(game,key,list(map(len,scene[0])),flush=True)
    feed,output,digest=linked(arm,'release',game,key,scene)
    assert linked(arm,'debug',game,key,scene)==(feed,output,digest)
    lut=struct.unpack('<64H',check.rx.cpu.video.palette())
    rgb=[bytes((c<<3)|(c>>2) for c in ((word>>shift)&31 for shift in (0,5,10))) for word in lut]
    wanted=[b''.join(rgb[x] for x in scene[2])]*3
    tables=[list(check.rows(scroll)) for page,scroll,oam in output]
    print('cuts',tables[0],'feed',len(feed.splitlines()),'digest',digest,flush=True)
    return feed,output,digest,wanted

def compare(game,key):
    scene=frame(game,key)
    flat=[i for i,r in enumerate(scene[0][4]) if r>>49&1]
    reference=None
    for edition in (1457,1458):
        for mode in ['release','debug']:
            src=P/f'nes-window{edition}/candidate'
            test=linked(src,mode,game,key,scene)
            if reference is None:reference=test
            else:assert reference==test,(game,key,edition,mode)
    feed,output,digest=reference
    tables=[list(check.rows(scroll)) for _,scroll,_ in output]
    assert tables[0]==tables[1]==tables[2]
    result=dict(game=game,key=key,raw=flat,board=BOARDS[game],table=tables[0],
                packets=len(feed.splitlines()),feed_sha256=hashlib.sha256(feed).hexdigest(),
                pixels_cgram=digest,source_sha256=hashlib.sha256(scene[2]).hexdigest(),
                original_pixels=len(scene[2]),equal_profiles=['1457-release','1457-debug','1458-release','1458-debug'])
    print(result,flush=True)
    (OUT/f'link-{key}.json').write_text(json.dumps(result,indent=2)+'\n')

def aligned(key):
    """Repeat the test on the final ARM build once both profiles exist."""
    ref=json.loads((OUT/f'link-{key}.json').read_bytes())
    game=ref['game']
    scene=frame(game,key)
    src=P/'nes-window1458/aligned'
    modes=[]
    for mode in ('release','debug'):
        feed,output,digest=linked(src,mode,game,key,scene)
        got=hashlib.sha256(feed).hexdigest()
        assert got==ref['feed_sha256'],(key,mode,got,ref['feed_sha256'])
        assert digest==ref['pixels_cgram']
        assert all([list(row) for row in check.rows(scroll)]==ref['table'] for _,scroll,_ in output)
        modes.append('1458-aligned-'+mode)
    ref['equal_profiles']=ref['equal_profiles'][:4]+modes
    (OUT/f'link-{key}.json').write_text(json.dumps(ref,indent=2)+'\n')
    print('PASS aligned',key,got,flush=True)

def sequence():
    """Drive four actual consecutive captures without a planner reset."""
    keys=[f'catrun{i}' for i in range(1,5)]
    frames=[frame('cat',k) for k in keys]
    ref=None
    for folder in ('candidate','aligned'):
        for mode in ('release','debug'):
            result=linked(P/'nes-window1458'/folder,mode,'cat',keys[0],frames[0],frames)
            if ref is None:ref=result
            assert result==ref,(folder,mode)
    feed,out,digest=ref
    manifest=dict(keys=keys,profiles=4,packets=len(feed.splitlines()),
                  feed_sha256=hashlib.sha256(feed).hexdigest(),pixels_cgram=digest,
                  tables=[list(check.rows(scroll)) for page,scroll,oam in out])
    (OUT/'sequence.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('PASS sequence',manifest['feed_sha256'])

def layout_comparison(pixels,png):
    """Compare pixel positions separately from RGB palette calibration."""
    from PIL import Image
    from collections import Counter,defaultdict
    lut=struct.unpack('<64H',check.rx.cpu.video.palette())
    with Image.open(png) as source:
        assert source.size==(256,240)
        screen=source.crop((0,8,256,232)).convert('RGB').tobytes()
    a,b=defaultdict(Counter),defaultdict(Counter)
    for pos,value in enumerate(pixels):
        x=lut[value]
        y=screen[3*pos:3*pos+3]
        a[x][y]+=1
        b[y][x]+=1
    forward={color:c.most_common(1)[0][0] for color,c in a.items()}
    mismatches=[(pos%256,pos//256) for pos,value in enumerate(pixels)
                if forward[lut[value]]!=screen[3*pos:3*pos+3]]
    return dict(forward=len(mismatches),reverse=len(pixels)-sum(max(c.values()) for c in b.values()),
                mismatched_rows=sorted({y for x,y in mismatches}),first_positions=mismatches[:10])

def interrupts(key):
    """Recover CPU probes from the non-intrusive CATBUS display statements."""
    values={}
    for row in (OUT/f'{key}-vsim.log').read_text(errors='replace').splitlines():
        if not row.startswith('# CATBUS '):continue
        _,_,index,y,x,rd,addr,data=row.split()
        addr=int(addr,16)
        if addr==0xfccd:
            what='nmi_entry'
        elif addr==0xc001:
            what='irq_reload'
        elif addr==0x2005 and int(y)<240 and int(data,16)==0:
            what='hud_scroll_x'
        else:continue
        values.setdefault(int(index),{}).setdefault(what,[]).append((int(y),int(x)))
    for index,frame_data in values.items():
        control=key=='catrun' and index==0
        assert len(frame_data['nmi_entry'])==(2 if control else 1)
        assert len(frame_data['irq_reload'])==(2 if control else 1)
        assert frame_data['hud_scroll_x'][-1][0]==(192 if control else 175)
    assert len(values)==(5 if key=='catrun' else 1)
    return values

def summary():
    """Bind the linked checks to the original local ROMs, slots and pin samples."""
    from scenes1458 import state
    from scenes1458castle import GAME as us,load
    def digest(raw):
        return hashlib.sha256(raw).hexdigest()
    from scenes1458akuma import GAME as ak,load as load_ak
    records=[]
    for key in CASES:
        entry=json.loads((OUT/f'link-{key}.json').read_bytes())
        archived=key in ('a','b','castle')
        folder=P/'nes-window1360/trial02' if archived else OUT
        parts,_,pixels=frame(entry['game'],key)
        assert digest(pixels)==entry['source_sha256']
        assert entry['raw']==[i for i,r in enumerate(parts[4]) if r>>49&1]
        assert len(entry['equal_profiles'])==6
        entry['capture_source']=('retained US staircase NMI' if key=='castle' else
                                 'negative control: synthetic duplicate NMI' if key=='catfield' else
                                 'following field after synthetic duplicate NMI' if key.startswith('catrun') else
                                 'Mesen NMI after unpause' if key=='catnmi' else
                                 'supplied slot START x2 then idle x4' if key=='active5' else
                                 'supplied slot')
        entry['pin_sha256']=digest((folder/f'{key}-pins.txt').read_bytes())
        entry['capture_lengths']=list(map(len,parts))
        if key in ('catfield','latest','akuma','catnmi') or key.startswith('catrun'):
            png='catfield' if key=='catnmi' else key
            entry['mesen_layout_errors']=layout_comparison(pixels,OUT/f'{png}.png')
            entry['reference_picture']=png+'.png'
        records.append(entry)
    report=dict(scope='Three repeated generations per pose. No wall-clock, hardware fault rate or complete level claims.',
                rom_sha256=dict(cat=digest(GAME.read_bytes()),castle=digest(us.read_bytes()),akuma=digest(ak.read_bytes())),
                state_payload_sha256=dict(cat=digest(state()),a=digest(slot('a')),b=digest(slot('b')),latest=digest(load()),akuma=digest(load_ak())),
                cat_cpu_negative_and_four_following=interrupts('catrun'),
                cat_cpu_matched=interrupts('catnmi'),
                akuma_mesen=json.loads((OUT/'akuma-pc.json').read_bytes()),
                sequential_cat=json.loads((OUT/'sequence.json').read_bytes()),poses=records)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS: bound',len(records),'poses')

if __name__=='__main__':
    if sys.argv[1:]==['--summary']:
        summary()
        raise SystemExit
    if sys.argv[1:]==['--sequence']:
        sequence()
        raise SystemExit
    if sys.argv[1:2]==['--aligned']:
        for key in sys.argv[2:] or CASES:aligned(key)
        raise SystemExit
    for key in sys.argv[1:] or ['cat','a','b']:
        compare('castle' if key in ('a','b','castle','latest') else 'akuma' if key=='akuma' else 'cat',key)
