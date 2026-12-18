"""Run with the repository FLOAT wrapper, one simulation at a time."""
import shutil
import sys
from prepare_boards1319 import OUT,TREE,PROBES
from play_boards1319 import CAP,CARTS,GAMES,rom
from test_boards1311 import change,geometry_cases
from test_cart1142 import reset_guard
from test_cart1102 import seed,run
from test_cart1115 import display
import loader_cart1102 as spi


def scene(key):
    state=seed(key,OUT=CAP)
    assert state[40]&16
    state[20]&=~8
    return state


def play(root,key,legacy=False):
    name,crc=GAMES[key]
    tree=name if legacy else TREE
    if legacy:
        root=root/'legacy'
        root.mkdir(exist_ok=True)
        original='1106/fit-m4lc' if name=='m4lc' else '1116/fit-txs'
        if not (root/name).exists():
            shutil.copytree(PROBES/('nes-cart'+original)/'inputs',root/name)
    chips={tree:CARTS[name]}
    games={key:(tree,crc)}
    def adapt(tb):
        return tb if legacy else change(tb,'nes_probe core(',f"nes_probe core(.mt_small(1'b{int(name=='txs')}),")
    run(key,OUT=root,GAMES=games,CARTS=chips,rom=rom,seed=scene,record_trace=True,adapt=adapt)
    if not legacy:
        spi.checkpoint(OUT=root,CARTS=chips,cart_name=tree,scene=key)
        for p in root.glob('checkpoint-*.log'):
            shutil.copyfile(p,root/(key+'-'+p.name))
        display(key,OUT=root,GAMES=games,edition=1319)


def io(root,name):
    tx=int(name=='txs')
    def transfer(tb):
        tb=reset_guard(tb)
        tb=change(tb,"edge_write(n-1);","edge_write(prg+'h1ffff);edge_write(prg+'h20000);edge_write(n-1);")
        tb=change(tb,"addr+=n-prg","addr+='h20000")
        tb=geometry_cases(tb,tx,prefix='mt',family='bd')
        return change(tb,'.read_reset(!running),.load_begin(first),.mt_small(mt_small),',
                      '.read_reset(!running),.load_begin(first),')
    spi.loader(TREE,OUT=root,CARTS={TREE:CARTS[name]},adapt=transfer)
    for p in root.glob('loader-'+TREE+'-*.log'):
        shutil.copyfile(p,root/p.name.replace(TREE,name))
    b=root/TREE
    tb=(spi.TESTS/'cart1105_tb.sv').read_text().replace('@P@','18').replace('@C@','18')
    tb=change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{118 if tx else 4}),")
    if tx:
        tb=tb[:tb.index("   ppu='h2800;")]+tb[tb.index("   write_reg('ha001,"):]
    tb=change(tb,"   write_reg('ha001,'h80);","""   for(int mode=0;mode<2;mode++)begin
    for(int layout=0;layout<16;layout++)begin
     for(int r=0;r<(mode?4:2);r++)begin
      write_reg('h8000,128*mode+(mode?2:0)+r);
      write_reg('h8001,(layout[r]<<7)+2*r);
     end
     for(int m=0;m<2;m++)begin
      write_reg('ha000,m);
      for(int k=0;k<4;k++)begin
       ppu='h2000+1024*k+123;#2;
       if(a10!==(@PAGE@) || chr!=='h3a007b+1024*a10)$fatal(1,"page %d %d %d %d",mode,layout,k,m);
      end
     end
    end
   end
   write_reg('ha001,'h80);""".replace('@PAGE@','layout[mode?k:k/2]' if tx else 'm?k[1]:k[0]'))
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers-'+name,b,'cart1105_tb',units+tb.replace('reset mirror, switch',name+' 256 CIRAM cases'),'',OUT=root)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        if key in CARTS:io(root,key)
        elif key.startswith('legacy-'):play(root,key[7:],True)
        else:play(root,key)
        print('PASS',key,flush=True)
