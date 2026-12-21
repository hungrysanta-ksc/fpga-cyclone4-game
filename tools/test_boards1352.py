# SPDX-License-Identifier: MIT
from pathlib import Path
import sys,shutil,zlib,struct
from prepare_boards1351 import PROBES,OUT as PRIOR,TREE,LARGE,SMALL
from play_cart1160 import rom
from scene_cart1160 import adapt
from test_cart1102 import run
import loader_cart1102 as spi

OUT=PROBES/'nes-window1352'
BASE=PRIOR/'trial01'/TREE


def slot(i):
    for p in (Path.home()/'Downloads').glob(f'bc1f179e-100000-{i}a-*.nsv'):
        d=p.read_bytes()
        crc={1:0xad2604ce,2:0x090ded29}[i]
        if zlib.crc32(d[36:])!=crc:continue
        assert struct.unpack('<9I',d[:36])==(0x5353454e,1,0xbc1f179e,0x100000,i,284424,1,crc,zlib.crc32(d[:32]))
        return d[36:]
    raise FileNotFoundError(i)


def play(root,key):
    if root==OUT/'base' and not (root/TREE).exists():shutil.copytree(BASE,root/TREE)
    assert (root/TREE).is_dir()
    z=key.startswith('slot')
    tag='z2' if z else 'gaiden'
    def patch(tb):
        tb=adapt(tb,tag)
        tb=tb.replace('nes_probe core(',"nes_probe core(.mw_small(1'b"+str(int(not z))+"),")
        if z:
            tb=tb.replace('if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','')
            tb=tb.replace('if(initial_frame && nmi_entries!=1)','if(0)').replace('if(nmi_entries!=0)','if(0)')
        return tb
    def seed(k):
        if z:return slot(int(k[-1]))
        import scene_cart1160 as cart
        cart.OUT=OUT/'idle'
        return cart.scene(tag,k)
    run(key,OUT=root,CARTS={TREE:(185 if z else 184,20,18,1)},GAMES={key:(TREE,0)},
        rom=lambda _:rom(tag),seed=seed,buttons=0,adapt=patch,pins_only=True)


def replay(root,key):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(" dut("," dut(.snapshot_conflict(1'b0),")
    files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    for name,b in [('legacy',LARGE if key.startswith('slot') else SMALL),('replay-1352',root/TREE)]:
        spi.run(name+'-'+key,b,'replay1106',tb,files,OUT=root,pins=root/(key+'-pins.txt'))


def irq(root):
    tb="""module split1352;
 bit clk,reset=1,ce=1,freeze,rd,wr,render,restore;
 reg [15:0] ca;
 reg [7:0] val;
 wire irq;
 cart_top cart(.clk(clk),.ce(ce),.paused(freeze),.reset(reset),.prg_ain(ca),.prg_write(wr),
  .prg_read(rd),.prg_din(val),.irq(irq),.render(render),.line(9'd159),.dot(9'd3),
  .SaveStateBus_load(restore),.SaveStateBus_wren(restore),.SaveStateBus_Adr(10'd32),
  .SaveStateBus_Din(64'h@REG@),.Savestate_MAPRAMactive(1'b0));
 task tick;#2 clk=1;#2 clk=0;endtask
 initial begin
   tick();reset=0;
   for(int j=0;j<2;j++)begin
     restore=1;tick();restore=0;
     if(cart.pending!==1 || irq!==0)$fatal(1,"slot");
     rd=1;ca=16'hfffc;tick();
     ca=16'hfffa+j;ce=0;tick();ce=1;freeze=1;tick();freeze=0;
     if(cart.pending!==1)$fatal(1,"early clear");
     tick();rd=0;
     wr=1;ca=16'h5203;val=159;tick();ca=16'h5204;val=128;tick();wr=0;
     if(irq!==@OLD@)$fatal(1,"NMI acknowledgement");
     render=1;tick();render=0;
     if(irq!==1)$fatal(1,"new compare");
     rd=1;tick();rd=0;
     if(irq!==0)$fatal(1,"status ack");
   end
   $display("PASS vector pair old=@OLD@");$finish;
 end
endmodule
"""
    tb=tb.replace('@REG@',f'{struct.unpack_from("<Q",slot(1),33*8)[0]:016x}')
    for tag,tree in [('separate',LARGE),('merged',BASE),('fixed',root/TREE)]:
        wire='' if tree==LARGE else ".mw_small(1'b0),"
        spi.run(tag+'-irq',tree,'split1352',tb.replace('cart(', 'cart('+wire).replace('@OLD@',str(int(tag!='fixed'))),'cart_nrom',OUT=root)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        if key=='irq':
            irq(root)
            continue
        if ':' in key:
            from test_boards1351 import test
            test(root,*key.split(':'))
            print('PASS',key,flush=True)
            continue
        if key.startswith('reuse-'):
            key=key[6:]
            # Only reuse the NES core phase. The compact/raster receiver and
            # SNES client are replayed separately with final inputs.
            source=OUT/('base' if key=='slot2' else 'trial01')
            if key=='slot2':
                assert struct.unpack_from('<Q',slot(2),33*8)[0]>>43&1==0
            else:
                assert (source/TREE/'cart_nrom.sv').read_bytes()==(root/TREE/'cart_nrom.sv').read_bytes()
            shutil.copyfile(source/(key+'-pins.txt'),root/(key+'-pins.txt'))
        else:play(root,key)
        replay(root,key)
        print('PASS',key,flush=True)
