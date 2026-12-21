# SPDX-License-Identifier: MIT
"""Replay identical input pins, including one artificial row at each capacity boundary."""
from replay_boards1360 import T,OUT as PRIOR
from test_boards1359 import change,checkpoint,boot
from guards_boards1359 import boundary,write_edges,addresses
from prepare_boards1359 import MODES,TREE
import loader_cart1102 as spi
from unittest.mock import patch
from plan_cart1106 import fields
import sys,shutil

def capture(root,k):
    limit=k in ('limit7','limit8')
    old=k in ('castle','stairs','slot','n5940','n7200','dream','danpei2','knight2','knight3')
    source=PRIOR/'trial01' if old else T/'base'
    pins='a73' if limit or k=='short' else k
    dest=root/(k+'-pins.txt')
    shutil.copyfile(source/(pins+'-pins.txt'),dest)
    wide=int(k in ('knight2','knight3','danpei2','dream'))
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=change(tb,'.rom_fault(',f".mz_ext(1'b{wide}),.snapshot_conflict(1'b0),.rom_fault(")
    if k=='short':
        # Duplicate the penultimate pixel instead of delivering the last one.
        tb=change(tb,'dot=x;color=rgb;', 'dot=(y==231 && x==257)?256:x;color=rgb;')
        tb=change(tb,'  if(geometry_valid)begin',"""  query_index=0;tick();
  if(geometry_valid!==0 || patch_errors[2:1]!==2'b11 || hit || data!==0)$fatal(1,"partial row exposed");
  if(geometry_valid)begin""")
    if limit:
        # Both pattern planes fetch the neighbouring tile. This changes one
        # BG cell once the 32nd group is full and advances the spill by 2/3 lines.
        tb=change(tb,'   ppu_ce=1;',f"""   if(scanline=={227 if k=='limit7' else 226} && (dot==6 || dot==8))
    physical_address=physical_address ^ 22'h10;
   ppu_ce=1;""")
        if k=='limit8':
            tb=change(tb,'  if(geometry_valid)begin',"""  query_index=0;tick();
  if(geometry_valid!==0 || patch_errors!==8 || patch_count!==7 || hit || data!==0)$fatal(1,"eighth slot exposed");
  if(geometry_valid)begin""")
    files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    spi.run('replay-1360-'+k,root/TREE,'replay1106',tb,files,OUT=root,pins=dest)
    parts=fields(k,OUT=root,edition=1360)
    print(k,list(map(len,parts)),flush=True)
    if k in ('limit8','short'):assert not any(parts)
    else:assert parts[0]
    if k=='limit7':assert len(parts[7])==1792
    if old:assert parts==fields(k,OUT=source,edition=1359)

def loader(root):
    simulate=spi.run
    def inject(n,b,t,sv,*args,**kw):
        # The older directed test presets the last byte of the last page.
        if 'reg page_full;' in (root/TREE/'nes_rom_loader.sv').read_text():
            sv=change(sv,'top.boot.loader.low_full=1;','top.boot.loader.low_full=1;top.boot.loader.page_full=1;')
        return simulate(n,b,t,sv,*args,**kw)
    for name in MODES:
        write_edges(root,name)
        with patch.object(spi,'run',inject):boot(root,name)
    boundary(root)
    addresses(root)

if __name__=='__main__':
    root=T/sys.argv[1]
    for k in sys.argv[2:]:
        if k=='loader':loader(root)
        elif k=='checkpoint':
            for slot in ('a','b'):
                f=slot+'-gameplay.bin'
                shutil.copyfile(T/'base'/f,root/f)
                checkpoint(root,slot)
        else:
            capture(root,k)
            if k=='limit8':capture(root,'short')
        print('PASS',k,flush=True)
