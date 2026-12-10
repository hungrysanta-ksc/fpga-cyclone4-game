"""Replay the two local physical saves in Mesen and bind the next room to RTL."""
import json,struct,sys,zlib
from pathlib import Path
from prepare_cart1114 import OUT,PRIOR,ROOT,BOARD,ARGS,rom
from probe_surom1085 import run_script
import test_cart1112 as ex
import loader_cart1102 as spi

def slot(bank):
    d=(Path.home()/'Downloads'/f'7cc9c669-60000-1{bank}-Castlevani.nsv').read_bytes()
    assert struct.unpack_from('<4s6I',d)==(b'NESS',1,0x7cc9c669,393216,1,22280,1 if bank=='a' else 2)
    assert len(d)==22316 and struct.unpack_from('<II',d,28)==(zlib.crc32(d[36:]),zlib.crc32(d[:32]))
    return d[36:]

def reference(bank,up):
    data=slot(bank)
    name=bank+('-up' if up else '-still')
    raw=run_script(name,rom('castle'),'castle1114',OUT,SLOT=json.dumps(data.hex()),
                   UP=str(up).lower())
    return parse(name,raw)

def parse(name,raw):
    pos=0
    records=[]
    while pos<len(raw):
        i,n,h,a,b=struct.unpack_from('<5I',raw,pos)
        pos+=20
        assert len(records)==i
        snap=raw[pos:pos+a]
        png=raw[pos+a:pos+a+b]
        pos+=a+b
        assert png.startswith(b'\x89PNG')
        records.append((n,h,snap,png))
    assert len(records)==160
    (OUT/(name+'.json')).write_text(json.dumps([(n,h,len(s)) for n,h,s,p in records]))
    for i,(n,h,s,p) in enumerate(records):
        (OUT/f'{name}{i}.png').write_bytes(p)
    print(name,[(i,n) for i,(n,h,s,p) in enumerate(records) if not i or (n==1)!=(records[i-1][0]==1)],flush=True)
    return records

def bind(i=80):
    a=parse('b-up',(OUT/'b-up.trace').read_bytes())
    snap=a[i][2]
    data=snap.rsplit(b'HISTORY',1)[0]
    assert len(data.split(b'\n',1)[1])==4384+12+1024
    (OUT/'reference').mkdir(exist_ok=True)
    (OUT/'reference/castle.trace').write_bytes(snap+a[i][3])
    (OUT/'castle.trace').write_bytes(data[:-1024]+a[i][3])
    (OUT/'following').mkdir(exist_ok=True)
    (OUT/'following/castle.png').write_bytes(a[i+1][3])

def scene(key):
    data=(OUT/'reference/castle.trace').read_bytes().rsplit(b'HISTORY',1)[0]
    return ex.scene(key,OUT=OUT,exram=data[-1024:])

def gameplay():
    ex.gameplay('castle',scene=scene,ARGS=ARGS,OUT=OUT,name='ex5s')

def replay(board,tag,pins=None):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('.rom_fault(', ".snapshot_conflict(1'b0),.rom_fault(")
    tb=tb.replace('  repeat(500)tick();','  repeat(500)tick(); $display("DETAIL compact=%h raster=%h",dut.compact_errors,dut.raster_errors);')
    spi.run('replay-'+tag+'-castle',board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=pins or OUT/'castle-pins.txt')

def display():
    replay(PRIOR/'ex5s','1113')
    replay(BOARD,'1114')


def reference_all():
    for bank in "ab":
        for up in (False,True):reference(bank,up)
    bind()

def extras():
    spi.loader('ex5s',OUT=OUT,CARTS=ARGS['CARTS'])
    spi.run('registers-ex5s',BOARD,'ex5s_tb',(spi.TESTS/'cart1113_tb.sv').read_text(),
            'nes_exrom_voyage1073 cart_nrom',OUT=OUT)

    replay(BOARD,'opening',PRIOR/'castle-pins.txt')

if __name__=='__main__':
    for action in sys.argv[1:] or ['extras','gameplay','display']:
        {'reference':reference_all,'extras':extras,'gameplay':gameplay,'display':display}[action]()
