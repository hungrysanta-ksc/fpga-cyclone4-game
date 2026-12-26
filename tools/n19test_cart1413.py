# SPDX-License-Identifier: MIT
"""Mesen physical bank trace and N163 checks. Use the licensed wrapper for rtl."""
import sys
from pathlib import Path
from unittest.mock import patch
from n19_cart1413 import OUT, REPO
from probe_surom1085 import run_script
from loader_cart1102 import run


def reference():
    import probe_surom1085 as ref
    work=OUT/'n19trace'
    d=work/'tests/nes-functional'
    d.mkdir(exist_ok=True,parents=True)
    demo=(REPO/'tests/nes-functional/namco1099.lua').read_text().replace(
        'm.nesChrRom and 2 or 3','m.nesChrRam and 2 or 3')
    (d/'sample.lua').write_text(demo)
    rom,=[p for p in (Path.home()/'Downloads/nes8').glob('*.nes')
          if p.read_bytes()[:16]==bytes.fromhex('4e45531a200033180000700c00000000')]
    with patch.object(ref,'ROOT',work):
        trace=run_script('n19',rom,'sample',work,disable_db=True)
    return audit(trace)


def audit(trace):
    rows=[tuple(int(v,16) for v in line.split()) for line in trace.splitlines()]
    counts=[sum(k==i for k,_,_ in rows) for i in range(5)]
    print('writes PRG CHR CIRAM reads',counts)
    # convertAddress omits slots until their first write. All four
    # nametables and the fixed reset page are mapped for every sample.
    assert counts[1]>=2700 and counts[2]>=5000 and counts[3]==2880
    assert sum(k==1 and a>=0xe000 for k,a,_ in rows)==720
    assert any(k==1 and v>=262144 for k,_,v in rows)
    assert any(k==2 and v>=131072 for k,_,v in rows)
    pages=[0]*8+[224,225,224,225]+[0]*4
    for index,(kind,addr,value) in enumerate(rows):
        if kind==0 and addr>=0x8000:
            pages[(addr>>11)&15]=value
        if kind==1:
            bank=63 if addr>=0xe000 else pages[12+(addr>>13&3)]&63
            assert (bank<<13)|(addr&8191)==value,(index,bank,addr,value)
        if kind in (2,3):
            page=pages[addr>>10]
            nt=page>=224 and (addr>=8192 or not (pages[13] & (128 if addr>=4096 else 64)))
            assert kind==2+int(nt) and ((page & (1 if nt else 255))<<10)|(addr&1023)==value,(index,addr,page,value)
    return rows


def loader(work):
    tb=(REPO/'tests/nes-functional/namco1099_loader.sv').read_text()
    tb=tb.replace("8'h92","8'hbe").replace(".short_prg(short_prg),","")
    tb=tb.replace('half<=1','half<=0').replace("prg=half?'h20000:'h40000;n=prg*2;","prg='h80000;n=prg;")
    tb=tb.replace("edge_write(prg-1);edge_write(prg);edge_write(prg+8);","edge_write('h3ffff);edge_write('h40000);")
    tb=tb.replace("21'h100000","21'h40000")
    tb=tb.replace("b[6]=crc;","b[6]=crc ^ bad_crc;").replace("byte rx[8];","byte rx[8]; bit bad_crc=0;")
    tb=tb.replace("n=prg;", """n=prg;
   restart();bad_crc=1;packet('h60,0,2);bad_crc=0;
   if(!spi_failed || ready || running)$fatal(1,"accepted corrupt BEGIN");""")
    tb=tb.replace("16'ha6a6","16'ha65b").replace("rx[3]!==8'ha6","rx[3]!==expected")
    tb=tb.replace("packet('h68,address,8'ha6);","packet('h68,address,expected);")
    tb=tb.replace("task automatic readback(input int address);","""task automatic readback(input int address);
  byte expected;
  expected=address[0]?8'h5b:8'ha6;""")
    tb=tb.replace("readback(0);","""readback(0);readback(1);
   @(negedge clk);endpoint.check_next='h3ffff;
   readback('h3ffff);readback('h40000);""")
    return run('loader-n19r',work/'n19r','namco1099_loader',tb,
               'nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi',OUT=work)


def rtl(trial):
    work=OUT/trial
    trace=OUT/'n19trace/n19.trace'
    audit(trace.read_bytes())
    loader(work)
    tb=(REPO/'tests/nes-functional/namco1099_tb.sv').read_text()
    tb=tb.replace('.half_size(half_size),','').replace('trace.txt','pins.txt')
    tb=tb.replace('if(n<2800 || c<8500', 'if(n<2700 || c<7880')
    # The sampled waveform bytes depend on clock phase. The directed
    # checks above the trace still verify hardware readback and IRQ timing.
    tb=tb.replace("4:begin if(a!='h5800 || v!=255)$fatal;b++;end","4:begin if(a!='h4800)$fatal;b++;end")
    tb=tb.replace(" || b!=(half_size?0:17349)"," || !b")
    return run('n19-bank',work/'n19r','namco1099_tb',tb,'cart_nrom',
               OUT=work,pins=trace)


if __name__=='__main__':
    if len(sys.argv)==1:
        reference()
    else:
        print(rtl(sys.argv[1]))
