"""Gameplay checkpoint, serial bus and physical ROM loader."""
from prepare_cart1142 import *
import sys
from test_cart1102 import seed
from test_cart1105 import test
from test_cart1115 import display
import loader_cart1102 as spi
import struct

def scene(key):
    state=seed(key,OUT=OUT)
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    assert row[0]=={'z1':3150,'z3':3450}[key] and row[8]==30 and row[13]==0
    banks=sum(v<<(8*i) for i,v in enumerate(row[-8:]))
    # IRQ is disabled here and the next enable reloads the full latch.
    control=(row[12]<<16)|(row[11]<<24)|(1<<(58 if key=='z1' else 59))
    struct.pack_into('<QQQ',state,33*8,banks,control,row[14]|(row[10]<<4))
    state[2*8+4]&=~8
    return state

def boot_serial():
    writes=[v for _,a,v in struct.iter_unpack('<HHB',(OUT/'z1-writes.bin').read_bytes()) if a==0x800d]
    assert len(writes)==9729 and writes.count(224)==128*9
    path=OUT/'serial.txt'
    path.write_text(''.join(f'{v:02x}\n' for v in writes))
    return path

def register_test():
    return ((spi.TESTS/'bandai1135_tb.sv').read_text().replace('9727','9728').replace('9728;n','9729;n').replace('boot 9728','boot 9729')
       .replace('saved[0:1]','saved[0:2]').replace('i<2;i','i<3;i').replace('n&127','n&255')
       .replace("  put('h800b,2);","""  snapshot();cold();restore();
  for(int k=0;k<8;k++)begin
   ppu=k*1024+43;#2;if(pattern!=='h20002b+255*1024)$fatal(1,"CHR checkpoint");
  end
  addr='h8000;#2;if(phys!=='h3c000 || !a10)$fatal(1,"PRG / mirror checkpoint");
  put('h800b,2);"""))
def test256():
    writes=[v for _,a,v in struct.iter_unpack('<HHB',(OUT/'z3-writes.bin').read_bytes()) if a==0x800d]
    assert len(writes)==17848 and writes.count(224)==2331
    path=OUT/'serial256.txt'
    path.write_text(''.join(f'{v:02x}\n' for v in writes))
    s=register_test().replace("3c007f","3c00ff").replace("9728","17847").replace("9729","17848")
    s=s.replace("n<128","n<256").replace("n=128","n=256").replace("writes!=128","writes!=256",1).replace("writes!=128","writes!=257").replace("address(127,1);readbyte(value(127)","address(255,1);readbyte(value(255)")
    s=s.replace("startbit();for(int k=0;k<7;k++)send(n>>k);send(r);ack();","""startbit();for(int k=7;k>=0;k--)send('ha0>>k);ack();
  for(int k=7;k>=0;k--)send(n>>k);ack();
  if(r)begin startbit();for(int k=7;k>=0;k--)send('ha1>>k);ack();end""")
    s=s.replace("checkbit((n>>k)&1)","checkbit((n>>(7-k))&1)").replace("send(value(n)>>k)","send(value(n)>>(7-k))")
    s=s.replace("if(samples%9==0)","if(samples<27 || samples%9==0)").replace("(value(samples/9)>>(samples%9-1))","(value((samples-27)/9)>>(8-samples%9))")
    s=s.replace("samples!=1152","samples!=2331").replace("128 ACK, 1024 data bits","2331 serial samples").replace("128 EEPROM","256 EEPROM")
    spi.run('registers-b16e',OUT/'b16e','bandai1135_tb',s,'cart_nrom nes_local_memory nes_native_ciram165 nes_checkpoint_memory',OUT=OUT,pins=path)

def reset_guard(tb):
    # Compare the optimized ready signal with the previous equation every
    # cycle, including asynchronous cancellation during active download.
    return tb.replace(" initial begin", """ int held=0,seen_ready=0;
 always @(negedge clk)begin
  #1;
  if(ready!==(!boot.loader.active_reset && !boot.loader.fault &&
     boot.loader.phase[1] && count<'h80000))$fatal(1,"ready differs");
  if(boot.loader.active_reset)begin
   held++;
   if(ready || loaded || running || !oe)$fatal(1,"reset leaked");
  end
  if(ready)seen_ready++;
 end
 initial begin""").replace("restart();bad_crc=1;", """restart();packet('h60,0,2);
   if(!ready)$fatal(1,"not receiving");
   #2;reset=1;#1;
   if(ready || loaded || running || !oe)$fatal(1,"asynchronous reset");
   restart();bad_crc=1;""").replace('$display("PASS b16e', '''if(!held || !seen_ready)$fatal(1,"ready coverage");
   $display("PASS reset guard held=%0d ready=%0d",held,seen_ready);
   $display("PASS b16e''')

if __name__=='__main__':
    for kind in sys.argv[1:] or ['registers','loader','game','display','registers3','loader3','game3','display3']:
        key='z3' if kind.endswith('3') else 'z1'
        if kind.startswith('game'):test(key,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES)
        elif kind.startswith('display'):display(key,OUT=OUT,GAMES=GAMES,edition=1142)
        elif kind=='registers':spi.run('registers-b159x',OUT/'b159x','bandai1135_tb',
            register_test(),'cart_nrom nes_local_memory nes_native_ciram165 nes_checkpoint_memory',OUT=OUT,pins=boot_serial())
        elif kind=='registers3':test256()
        elif kind.startswith('loader'):spi.loader(GAMES[key][0],OUT=OUT,CARTS=CARTS,adapt=reset_guard if key=='z3' else None)
        else:raise ValueError(kind)
