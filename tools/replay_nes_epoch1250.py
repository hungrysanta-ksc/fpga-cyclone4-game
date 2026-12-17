# SPDX-License-Identifier: MIT
"""Use the serial receiver's D1 bytes as ARM input. Check the fitted CPU separately."""
from pathlib import Path
import binascii,json,math,re,shutil,sys
from arm_nes_epoch1250 import W,run
from abort_nes_resume1247 import test
from bridge_nes_resume1247 import cart,contents
from replay_nes_resume1247 import verify
from replay_nes_recover1243 import P,load_pages,scene

def raw(core,index):
    pixels=[]
    for line in (core/"game-6.txt").read_text().splitlines():
        if not line.startswith(f"INPUT {index} "):continue
        rec=int(line.split()[2],16)
        addr=(rec>>64)&8191
        if rec>>93!=7 or not 4096<=addr<5888:continue
        assert addr==4096+len(pixels)
        n=(rec>>60)&15
        if n:pixels.extend((rec>>(6*j))&63 for j in reversed(range(n)))
        else:pixels.extend([rec&63]*((rec>>6)&511))
    assert len(pixels)==512
    chrdata=bytearray(2048)
    for j,value in enumerate(pixels):
        y,x=divmod(j,256)
        # The SNES client adds palette base 64 when rebuilding compact CHR.
        value|=64
        for bit in range(7):
            off=(x//8)*64+(bit//2)*16+y*2+(bit&1)
            chrdata[off]|=((value>>bit)&1)<<(7-x%8)
    return chrdata

def prepare(core,spi,out):
    sizes=json.loads((spi/"blocks.json").read_text())
    records=iter(bytes.fromhex(row[3:]) for row in (spi/"rx.txt").read_text().splitlines()
                 if row.startswith("d1 "))
    blocks=[]
    for lengths in sizes:
        page=[]
        for n in lengths:
            b=next(records)
            assert len(b)==n+2 and binascii.crc_hqx(b[:-2],65535)==int.from_bytes(b[-2:],"big")
            page.append(b[:-2])
        blocks.append(page)
    assert len(blocks)==4 and next(records,None) is None
    pages,oracle,h=load_pages(P)
    _,needed,side=scene(P,oracle,h)
    for first in (970,972):
        folder=out/str(first)
        run(folder,first,lambda g,_:blocks[g-970])
        trace=folder/"arrivals.tsv"
        for g in (first,first+1):
            # Upper 24 rows start at column 22 or 23. The cold allocator
            # clears 20 columns of left scroll history that the warm bank retained.
            pal,oam,hd=side[g]
            assert 22<=int.from_bytes(hd[1:3],"little")//8<=23
            page=bytearray(pages[g])
            for y in range(24):
                page[64*y+4:64*y+44]=bytes(40)
            pages[g]=bytes(page)
            side[g]=pal,oam,hd[:1121]+raw(core,g-970)+hd[3169:]
        verify(folder,trace,pages,side,needed,first,2)
        pair=bytearray(65536)
        for row in trace.read_text().splitlines():
            p,bulk=map(bytes.fromhex,row.split("\t"))
            if p[0] not in (2,7) or p[1]>2:continue
            off=(p[8]-1)*32768+(0,0x4000,0x5000)[p[1]]+int.from_bytes(p[10:12],"little")
            data=bulk or p[16:]
            pair[off:off+len(data)]=data
        (folder/"pair.bin").write_bytes(pair)

def replay(out,mesen):
    rom=cart(contents(P/"nes-window1248/fit02/inputs"))
    for first in (970,972):
        folder=out/str(first)
        costs=json.loads((folder/"cycles.json").read_text())
        lag=[math.ceil(21477272*((n+40)*8/2625000+ins*3/84000000)) for n,ins in costs]
        assert len(lag)==len((folder/"arrivals.tsv").read_text().splitlines())
        for lead in (6,24):
            base=P/f"nes-window1247/cpu07/stop-{lead}"
            for name in ("test.lua","queue.bin","dma.lua","side.lua","maps.bin","side.bin","queue.lua"):
                shutil.copy(base/name,folder)
            script,changed=re.subn(r"local lag=\{[^}]+\}","local lag={"+",".join(map(str,lag))+"}",
                                    (base/"legacy.lua").read_text())
            assert changed==1
            (folder/"legacy.lua").write_text(script)
            for mode in (("normal","revoke","stop") if first==970 else ("normal",)):
                test(mesen,folder,out/f"{first}-{lead}-{mode}",mode,rom,len(lag))

if __name__=="__main__":
    core,spi,out,mesen=map(Path,sys.argv[1:])
    out.mkdir()
    prepare(core,spi,out)
    replay(out,mesen)
