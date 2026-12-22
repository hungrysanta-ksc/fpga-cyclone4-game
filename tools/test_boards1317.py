"""Test both capacities of the same 195 bitstream. Run under Starter FLOAT."""
import shutil
import sys
from unittest.mock import patch
import test_cart1117 as prior
from test_boards1311 import geometry_cases,change
from test_cart1102 import run
from loader_cart1102 import loader,checkpoint
from prepare_cart1117 import CARTS,GAMES,rom
from prepare_boards1317 import OUT,TREE,BASE

CAP=OUT/'captures'


def scene(key):
    with patch.object(prior,'OUT',CAP):
        return prior.scene(key)


def play(root,key):
    name,crc=GAMES[key]
    chips={TREE:CARTS[name]}
    games={key:(TREE,crc)}
    run(key,OUT=root,GAMES=games,CARTS=chips,rom=rom,seed=scene,record_trace=True)
    checkpoint(OUT=root,CARTS=chips,cart_name=TREE,scene=key,words=2146)
    for p in root.glob('checkpoint-*.log'):
        shutil.copyfile(p,root/(key+'-'+p.name))
    with patch.object(prior,'OUT',root),patch.object(prior,'GAMES',games):
        prior.display(key)


def io(root,name):
    small=int(name=='mx195s')
    def transfer(tb):
        tb=geometry_cases(tb,small,prefix='mx',family='bc')
        tb=change(tb,'wire short_prg,',"""reg req=0;
 wire ready195,done195;
 reg [21:0] addr195;
 wire [21:0] tag195;
 int wait195;
 wire short_prg,""")
        tb=change(tb,".rom_request(1'b0),.rom_address(22'b0),",
                  ".rom_request(req),.rom_address(addr195),.rom_ready(ready195),.rom_response(done195),.rom_response_address(tag195),")
        # Drive the real request handshake instead of forcing the old pin mux.
        a=tb.index('   // Observe the final PSRAM')
        b=tb.index('   release boot.read_address;',a)+len('   release boot.read_address;')
        tb=tb[:a]+"""   @(negedge clk);
   if(!ready195)$fatal(1,"reader unavailable");
   addr195=(i<256?'h200000:0)+((i&255)<<10)+32;
   req=1;@(negedge clk);req=0;
   for(wait195=0;wait195<80 && !done195;wait195++)@(negedge clk);
   if(done195!==1 || tag195!==addr195)$fatal(1,"bad tag %h",addr195);
   if(boot.psram_address!==((addr195>>2) & ((i<256 && PROFILE=='ha0)?'h3f7fff:'h3fffff)))
    $fatal(1,"A17 mirror %h",boot.psram_address);"""+tb[b:]
        if not small:
            tb=change(tb,"edge_write(n-1);","edge_write(prg+'h1ffff);edge_write(prg+'h20000);edge_write(n-1);")
            tb=change(tb,"addr+=n-prg","addr+='h20000")
        return tb
    loader(TREE,OUT=root,CARTS={TREE:CARTS[name]},adapt=transfer)
    for p in root.glob('loader-'+TREE+'-*.log'):
        shutil.copyfile(p,root/p.name.replace(TREE,name))


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        if key in GAMES:play(root,key)
        elif key in CARTS:io(root,key)
        elif key=='mixed':
            with patch.object(prior,'OUT',root):
                prior.extras(TREE,BASE.parent.parent/'fit-e-mx195s/inputs')
        else:raise ValueError(key)
        print('PASS',key,flush=True)
