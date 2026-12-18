"""Replay the stage transition directly from the user slot under the FLOAT wrapper."""
from pathlib import Path
import shutil
import struct
import sys
import zlib
from prepare_boards1312 import OUT as PREV, PROBES
from test_boards1312 import rom, change
from test_cart1102 import run
from test_cart1137 import display

OUT=PROBES/'nes-window1313'


def slot():
    blob=next(b for p in (Path.home()/'Downloads').glob('406d4c9c-80000-1b-*.nsv')
              if zlib.crc32((b:=p.read_bytes())[36:])==0xecd5c261)
    data=blob[36:]
    assert len(data)==21264 and zlib.crc32(data)==0xecd5c261 and struct.unpack('<9I',blob[:36])==(
        0x5353454e,1,0x406d4c9c,0x80000,1,21264,2,zlib.crc32(data),zlib.crc32(blob[:32]))
    return data


def replay(root,key,*,OUT=OUT,gameplay='f372',edition=1313,buttons=0):
    name='m4lv' if key=='old' else 'm4v'
    if not (root/name).exists():
        shutil.copytree(PREV/'trial01/m4v' if name=='m4v' else PROBES/'nes-cart1138/fit-m4lv/inputs',root/name)
    def adapt(tb):
        if name=='m4v':
            tb=change(tb,'nes_probe core(', "nes_probe core(.m4_small(1'b0),")
            tb=change(tb,'nes_rom_early service(', "nes_rom_early service(.m4_small(1'b0),")
        return change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    games={key:(name,0x406d4c9c)}
    def scene(k):
        if not k.startswith('f'):
            return slot()
        from test_cart1102 import seed
        data=seed(k,OUT=OUT)
        data[20]&=~8
        return data
    run(key,OUT=root,GAMES=games,CARTS={name:(0x98,18,18,1)},seed=scene,
        rom=lambda _:rom('dec'),buttons=buttons,record_trace=True,pins_only=key!=gameplay,adapt=adapt)
    display(key,OUT=root,GAMES=games,edition=edition)


def verify_readback(tb,small):
    return change(tb,'   readback(0);',f"""   packet('h67,0,0);packet('h6a,0,0);
   if(spi_failed || rx[3]!==8'ha6)$fatal(1,"readback precondition");
   packet('h68,0,8'ha4);
   if(!spi_failed || running || endpoint.check_next!=0)$fatal(1,"wrong byte accepted");
   $display("REJECT mismatched ROM byte");
   restart();packet('h60,0,{67+4*small});packet('h62,n,0);packet('h66,0,0);
   readback(0);""")


def collect(root,key):
    # trial01 is the core run. Subsequent builds change only the ROM
    # verification SPI command and the downstream map collector.
    first=OUT/('trial01' if root.name=='trial04' else 'trial04')
    for path in (first/'m4v').rglob('*'):
        if path.is_file() and path.name not in ('nes_rom_spi.sv','nes_native_compact181.sv','nes_native_raster181.sv','nes_rom_loader.sv'):
            assert path.read_bytes()==(root/'m4v'/path.relative_to(first/'m4v')).read_bytes()
    if key in ('gun','dec','wood'):
        path=PREV/'trial01'/(key+'-pins.txt')
        # Baseline gameplay controls have no visible fine-X changes.
        for line in path.read_bytes().splitlines():
            bits=line.split()[1]
            if not 8<=int(bits[-329:-320],2)<232:continue
            dot=int(bits[-320:-311],2)
            if dot==1:start=bits[-207:-204]
            if 2<=dot<=257:assert start==bits[-207:-204]
    else:
        path=first/(key+'-pins.txt')
    shutil.copyfile(path,root/path.name)
    display(key,OUT=root,GAMES={key:('m4v',0)},edition=1313)


def palette_guard(root):
    # After a proven solid palette, change only colour 31. At the next
    # fine-X wave the old proof must be unusable, even with black pixels.
    path=root/'roundtrip-pins.txt'
    with (root/'guard-pins.txt').open('wb') as dest:
        for line in path.read_bytes().splitlines():
            gap,bits,y,x,c=line.split()
            if int(y,16)>=30:
                assert bits[-193:-187]==b'001111'
                bits=bits[:-193]+b'001110'+bits[-187:]
            dest.write(b' '.join([gap,bits,y,x,c])+b'\n')
    display('guard',OUT=root,GAMES={'guard':('m4v',0)},edition=1313)
    log=(root/'replay-1313-guard-vsim.log').read_text(errors='replace')
    assert 'valid=0 errors=0000000 patcherr=08' in log


if __name__=='__main__':
    from test_boards1312 import io,CARTS
    root=OUT/sys.argv[1]
    for key in sys.argv[2:] or ['new','old']:
        if key=='guard':
            palette_guard(root)
        elif key.startswith('capture:'):
            collect(root,key.split(':')[1])
        elif key in CARTS:
            io(root,key,guard=verify_readback)
        else:
            replay(root,key)
        print('PASS',key,flush=True)
