# SPDX-License-Identifier: MIT
"""Replay the saved boss approach with Right held from frame 210."""
import shutil,struct,sys,zlib
from pathlib import Path
from play_boards1320 import GAMES,CARTS,rom
from prepare_boards1320 import OUT as PRIOR,PROBES
from test_cart1102 import seed,run
from test_boards1311 import change
import loader_cart1102 as spi

OUT=PROBES/'nes-window1321'
OLD=PROBES/'nes-cart1106/fit-m4sc/inputs'
BASE=PRIOR/'trial04/m4h'


def slot():
    for p in (Path.home()/'Downloads').glob('394fd25a-60000-1b-*.nsv'):
        b=p.read_bytes()
        if len(b)!=21300 or zlib.crc32(b[36:])!=0x6c7cdf72:continue
        assert struct.unpack('<9I',b[:36])==(0x5353454e,1,0x394fd25a,0x60000,1,21264,4,0x6c7cdf72,zlib.crc32(b[:32]))
        return b[36:]
    raise FileNotFoundError('G.I. Joe slot 1 generation 4')


def reference():
    from play_boards1313 import reference
    cart=rom('joe')
    assert zlib.crc32(cart.read_bytes())==0x394fd25a
    reference(OUT,jump=slot(),button='right',cart=cart,nmi=0xef46,end=850)


def writes():
    import probe_surom1085 as ref
    path=OUT/'tests/nes-functional'
    src=(path/'resume.lua').read_text()
    src=src.replace('local shots={}',"""local shots={}
local writes={}
emu.addMemoryCallback(function(a,v)
 if frame<202 then return end
 local s=emu.getState()
 local y,x=s['ppu.scanline'],s['ppu.cycle']
 if y>=8 and y<232 then
  writes[#writes+1]=string.format('%d %d %d %d %d %d',frame,y,x,a,v,s['ppu.xScroll'])
 end
end,emu.callbackType.write,0x2000,0x2007)""")
    src=src.replace('if frame>=850 then out:close()',r"""if frame>=850 then
 out:write(table.concat(writes,'\n'))
 out:close()""")
    (path/'writes.lua').write_text(src)
    ref.ROOT=OUT
    raw=ref.run_script('writes',rom('joe'),'writes',OUT,disable_db=True,FRAME=202,HKROM='false',SU='false',BLANK_NMI='true')
    prefix=(OUT/'resume.trace').read_bytes()
    assert raw.startswith(prefix) and len(raw)>len(prefix)
    (OUT/'registers.txt').write_bytes(raw[len(prefix):])


def display(root,key):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    if key=='overflow':
        tb=change(tb,'if(0 && display_mask[3])',
                  "if(scanline==60 && dot==80)display_mask=8'h18; if(0 && display_mask[3])")
    if root.name!='old':
        small=int(key not in ('chip2','cat','srw2','arma'))
        tb=change(tb,'#(.TILE_QUERY(0)) dut(', f"#(.TILE_QUERY(0)) dut(.m4_small(1'b{small}),")
    tb=change(tb,' task tick;',""" always @(posedge clk) if(dut.row_finish && (dut.raster_patch || dut.compact_patch || dut.fetch_patch))
    $display("PATCH y=%d raster=%b compact=%b fetch=%b groups=%d",scanline,dut.raster_patch,dut.compact_patch,dut.fetch_patch,group_count);
 task tick;""")
    spi.run('replay-1321-'+key,root/'m4h','replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))


def play(root,key,full=False):
    def adapt(tb):
        if root.name=='old':return tb
        tb=change(tb,'nes_probe core(',"nes_probe core(.mt_small(1'b0),.m4_small(1'b1),")
        return change(tb,'nes_rom_early service(',"nes_rom_early service(.m4_small(1'b1),")
    def state(k):
        if k=='slot':return slot()
        s=seed(k,OUT=OUT)
        s[20]&=~8
        return s
    run(key,OUT=root,GAMES={key:('m4h',0x394fd25a)},CARTS={'m4h':CARTS['m4sc']},seed=state,
        rom=lambda _:rom('joe'),buttons=128,record_trace=True,pins_only=not full,adapt=adapt)
    display(root,key)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    root.mkdir(exist_ok=True,parents=True)
    for key in sys.argv[2:]:
        if key=='reference':reference()
        elif key=='writes':writes()
        else:
            if not (root/'m4h').exists():shutil.copytree(OLD if root.name=='old' else BASE,root/'m4h')
            if key in CARTS:
                from test_boards1320 import io
                io(root,key)
            elif key=='overflow':
                shutil.copyfile(OUT/'base/f460-pins.txt',root/'overflow-pins.txt')
                display(root,key)
            elif key=='saved':
                shutil.copyfile(OUT/'trial04/slot-pins.txt',root/'slot-pins.txt')
                display(root,'slot')
            elif key.startswith('capture:'):
                k=key.split(':')[1]
                src=(PRIOR/('trial04' if k in ('banana','joe','joe-start','uninvited') else 'trial02')) if k in GAMES or k=='joe-start' else OUT/'base'
                shutil.copyfile(src/(k+'-pins.txt'),root/(k+'-pins.txt'))
                display(root,k)
            else:
                k=key.removeprefix('full:')
                play(root,k,key.startswith('full:'))
                if key.startswith('full:'):
                    spi.checkpoint(OUT=root,CARTS={'m4h':CARTS['m4sc']},cart_name='m4h',scene=k)
        print('DONE',key,flush=True)
