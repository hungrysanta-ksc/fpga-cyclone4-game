from play_cart1144 import *
from test_cart1102 import run,seed
from test_cart1115 import display
from test_cart1105 import test
from test_cart1142 import reset_guard
import traceback,struct,hashlib
import loader_cart1102 as spi
def scene(key):
    state=seed(key,OUT=OUT)
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    assert row[13]==0
    banks=sum(v<<(8*i) for i,v in enumerate(row[-8:]))
    struct.pack_into('<QQ',state,33*8,banks,(row[10]<<22)|(row[14]<<18)|(row[11]<<8)|row[12])
    state[20]&=~8
    return state
def pad(frame):
    return (int(frame>220 and frame%31<5) | (8 if 140<frame<1700 and frame%111<6 else 0)
            | (128 if frame>1950 and frame%300<90 else 0) | (32 if frame>2200 and frame%300>200 else 0))

def trial(key,full):
    game=key.rstrip('0123456789')
    games={key:GAMES[game]}
    args=dict(OUT=OUT,CARTS=CARTS,GAMES=games,rom=lambda _:rom(game))
    frame=int((OUT/(key+'.trace')).read_bytes().split(b' ',1)[0])
    # Match the controller at NMI. Replay one PPU frame. Checkpoint stress
    # can additionally use the original held-Up trajectory in a separate run.
    buttons=pad(frame)
    if full:
        test(key,OUT=OUT,CARTS=CARTS,GAMES=games,scene=scene,ARGS=dict(args,buttons=buttons))
    else:
        alias=key+'sync'
        (OUT/(alias+'.trace')).write_bytes((OUT/(key+'.trace')).read_bytes())
        args['GAMES']={alias:GAMES[game]}
        run(alias,seed=scene,pins_only=True,buttons=buttons,**args)
        (OUT/(key+'-pins.txt')).write_bytes((OUT/(alias+'-pins.txt')).read_bytes())
    display(key,OUT=OUT,GAMES=games,edition=1144)
    pins=(OUT/(key+'-pins.txt')).read_bytes()
    (OUT/(key+'-pad.txt')).write_text(f'{frame} {buttons} {hashlib.sha256(pins).hexdigest()}')

def registers(name):
    width=CARTS[name][1]
    tb=(spi.TESTS/'bandai1135_tb.sv').read_text().split(' task automatic port')[0]
    tb+=f""" localparam int MASK={2**width-1};
 initial begin
  cold();
  for(int b=0;b<16;b++)begin
   put('h7ff8,b);addr='h8000;#1;
   if(phys!==((b<<14)&MASK))$fatal(1,"PRG");
   put('h8008,b+1);addr='h8000;#1;
   if(phys!==((b<<14)&MASK))$fatal(1,"upper write");
   addr='hffff;#1;if(phys!==MASK)$fatal(1,"fixed");
  end
  for(int i=0;i<8;i++)begin
   ppu=i<<10;addr='h6000+i;data=248+i;wr=1;#1;
   if(hint!==(22'h200000|(((248+i)<<10)&MASK)))$fatal(1,"preview");
   step();wr=0;#1;if(pattern!==hint)$fatal(1,"CHR");
  end
  for(int m=0;m<4;m++)begin
   put('h6009,m);
   for(int i=0;i<4;i++)begin
    ppu='h2000+(i<<10);#1;
    if(a10!==(m==0 ? i[0] : m==1 ? i[1] : m[0]))$fatal(1,"mirror");
   end
  end
  put('h600c,0);put('h600b,2);put('h600a,1);step();
  snapshot();paused=1;repeat(5)step();paused=0;
  if(irq || dut.counter!==1)$fatal(1,"pause");
  step();if(irq)$fatal(1,"early");step();if(!irq)$fatal(1,"late");
  put('h600a,0);if(irq)$fatal(1,"ack");
  cold();restore();step();if(irq)$fatal(1,"reload");step();
  if(!irq || drive || writes || dut.bank!=15 || dut.mirror!=3 || dut.chr!==64'hfffefdfcfbfaf9f8)$fatal(1,"state");
  $display("PASS Bandai FCG window banks preview IRQ pause restore");$finish;
 end
endmodule"""
    spi.run('registers-'+name,OUT/name,'bandai1135_tb',tb,
        'cart_nrom nes_local_memory nes_native_ciram165 nes_checkpoint_memory',OUT=OUT)

def guard(tb,name):
    limit=2**CARTS[name][1]+2**CARTS[name][2]
    return reset_guard(tb).replace("count<'h80000",f"count<'h{limit:x}")

def suite():
    from compare_cart120 import index
    todo=['registers',*CARTS]
    for game in GAMES:
        scan=index(OUT,game)
        assert not scan['unmatched_frame_indices'] and scan['paired']
        samples=sorted(set(scan['representatives']+scan['revisited']))
        assert 16 in samples
        todo.extend(('' if sample==16 else '+')+game+str(sample) for sample in samples)
    return todo

if __name__=='__main__':
    failed=[]
    for key in sys.argv[1:] or suite():
        try:
            if key=='registers':
                for name in CARTS:registers(name)
            elif key in CARTS:spi.loader(key,OUT=OUT,CARTS=CARTS,adapt=lambda tb:guard(tb,key))
            else:trial(key.lstrip('+'),not key.startswith('+'))
        except Exception:
            (OUT/(key+'-error.log')).write_text(traceback.format_exc())
            failed.append(key)
    if failed:raise RuntimeError(failed)
