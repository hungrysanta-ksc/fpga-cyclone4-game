# SPDX-License-Identifier: MIT
"""Run an unassisted intro NMI on the physical ROM reader with saturated CHR demand."""
from prepare_fps1370 import *
from test_boards1348 import config,run,play,CARTS,GAMES,rom
from capture_fps1370 import state
import test_cart1117 as mixed
from unittest.mock import patch
import traceback

def sample(trial,key,phase,old=False):
    root=trial/(('baseline' if old else 'wide')+str(phase))
    root.mkdir(exist_ok=True)
    if not (root/TREE).exists():shutil.copytree((REF if old else trial)/TREE,root/TREE)
    def inject(tb):
        tb=config(tb,'mx195s')
        assert tb.count('always #2.976 memclk=~memclk;')==1
        if phase==2:tb=tb.replace('always #2.976 memclk=~memclk;', 'initial begin #2.9;forever #2.976 memclk=~memclk;end')
        assert tb.count(".fill_request(1'b0)")==1
        tb=tb.replace(".fill_request(1'b0)",".fill_request(driving && !fill_pending)")
        tb=tb.replace('reg tracking=0;','').replace('reg fill_pending=0;', '''reg tracking=0;
wire driving=tracking && !pause_req && !sleeping && !paused && !core_reset;
reg fill_pending=0;''')
        tb=tb.replace("{4'h8,5'b0,fill_index[12:0]}","{4'h8,4'h1,fill_index[13:0]}")
        tb=tb.replace('nes_rom_early service(', '''
integer issued,returned,visible,elapsed,granted,fd1370;
initial fd1370=$fopen("slots.txt","w");
always @(posedge clk)begin
 if(!driving)begin
   issued<=0;returned<=0;elapsed<=0;visible<=0;fill_pending<=0;fill_index<=0;
 end else begin
   elapsed<=elapsed+1;
   if(arb.grant)begin
     if(fill_pending || core_req || !safe || !core.native_fill_slot || !mem_ready)$fatal(1,"grant");
     fill_pending<=1;issued<=issued+1;granted<=elapsed;
     if(core.core.scanline_ppu<240)visible<=visible+1;
   end
   if(fill_reply)begin
     if(!fill_pending || fill_error || mem_byte!==pattern[fill_key[16:0]] || elapsed-granted>7)$fatal(1,"bad fill");
     $fdisplay(fd1370,"%0d %0d",granted,elapsed);
     fill_pending<=0;fill_index<=fill_index+1'b1;returned<=returned+1;
   end
   if(arb_fault || service_fault || returned>issued)$fatal(1,"traffic");
 end
end
nes_rom_early service(''')
        return tb.replace('recording=0;complete=1;', '''recording=0;complete=1;
 $fclose(fd1370);
 $display("FILL clocks=%0d grants=%0d replies=%0d visible=%0d",elapsed,issued,returned,visible);
 if(!returned || issued-returned>1)$fatal(1,"no service");''')
    name,crc=GAMES['kuro']
    games={key:(TREE,crc)}
    run(key,OUT=root,GAMES=games,CARTS={TREE:CARTS[name]},seed=state,rom=lambda _:rom('kuro'),
        buttons=0,pins_only=True,adapt=inject,record_trace=True,extra_output='slots.txt')
    if not old and phase==1:
        with patch.object(mixed,'OUT',root),patch.object(mixed,'GAMES',games):mixed.display(key)
    print('PASS',key,root.name,flush=True)
if __name__=='__main__':
    trial=OUT/sys.argv[1]
    for arg in sys.argv[2:]:
        if arg=='guards':
            from test_boards1348 import mixed_path,spi,boundary
            for name in CARTS:
                mixed_path(trial,name)
                print('PASS mixed',name,flush=True)
            boundary(trial)
            shutil.copyfile(REF/'kuro-gameplay.bin',trial/'kuro-gameplay.bin')
            spi.checkpoint(OUT=trial,CARTS={TREE:CARTS['mx195s']},cart_name=TREE,scene='kuro',words=2146)
            print('PASS checkpoint',flush=True)
        elif ':' in arg:
            key,opt=arg.split(':')
            sample(trial,key,int(opt[-1]),opt.startswith('old'))
        else:play(trial,arg)
