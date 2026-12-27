# SPDX-License-Identifier: MIT
"""Shared cartridge arbitration with a continuous row reader. Run under the FLOAT wrapper."""
import shutil
import sys
import traceback
import scene_fps1427 as pc
from prepare_fps1427 import FINAL, NEW, OLD, OUT, TREE
from spi_fps1414 import run as spi


def pins(key,root,ref=None):
    # ppu_valid is consumed only with ppu_read. Compare even the unknown
    # bits of every other tap, PPU pixel and elapsed clock exactly.
    a=((ref or pc.NEW)/(key+'-pins.txt')).read_bytes().splitlines()
    b=(root/(key+'-pins.txt')).read_bytes().splitlines()
    assert len(a)==len(b)>76000
    changed=0
    for x,y in zip(a,b,strict=True):
        if x==y:continue
        r,s=x.split(),y.split()
        assert r[0]==s[0] and r[2:]==s[2:]
        assert len(r[1])==len(s[1])==352
        assert r[1][-275]==s[1][-275]==48
        assert {r[1][-274],s[1][-274]}=={48,49}
        assert r[1][:-274]==s[1][:-274] and r[1][-273:]==s[1][-273:]
        changed+=1
    return dict(samples=len(a),idle_valid_only=changed)


def stress(phase,chr_bits=15):
    def inject(tb):
        assert tb.count('always #2.976 memclk=~memclk;')==1
        if phase==2:tb=tb.replace('always #2.976 memclk=~memclk;', 'initial begin #2.9;forever #2.976 memclk=~memclk;end')
        assert tb.count(".fill_request(1'b0)")==1
        tb=tb.replace(".fill_request(1'b0)",".fill_request(driving && !fill_pending)")
        tb=tb.replace('reg tracking=0;','').replace('reg fill_pending=0;', '''reg tracking=0;
reg done1427=0;
wire driving=tracking && !done1427 && !pause_req && !sleeping && !paused && !core_reset;
reg fill_pending=0;''')
        tb=tb.replace(".SOURCE_HOLDS_KEY(1)",".SOURCE_HOLDS_KEY(0)")
        tb=tb.replace("{4'h8,5'b0,fill_index[12:0]}","{4'h8,4'b0,fill_index[12:3],1'b0,fill_index[2:0]}")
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
     if(!fill_pending || fill_error || mem_byte!==pattern[fill_key[14:0]] || arb.fill_response_address!==fill_key || elapsed-granted>7)$fatal(1,"bad fill key=%h got=%h data=%h want=%h err=%b cycles=%d",fill_key,arb.fill_response_address,mem_byte,pattern[fill_key[14:0]],fill_error,elapsed-granted);
     $fdisplay(fd1370,"%0d %0d",granted,elapsed);
     fill_pending<=0;fill_index<=fill_index+1'b1;returned<=returned+1;
   end
   if(arb_fault || service_fault || returned>issued)$fatal(1,"traffic");
 end
end
nes_rom_early service(''')
        if chr_bits==13:
            tb=tb.replace("4'b0,fill_index[12:3]", "5'b0,fill_index[11:3]")
        tb=tb.replace('pattern[fill_key[14:0]]',f'pattern[fill_key[{chr_bits-1}:0]]')
        return tb.replace('recording=0;complete=1;', '''recording=0;complete=1;
 done1427=1; $fclose(fd1370);
 $display("FILL clocks=%0d grants=%0d replies=%0d visible=%0d",elapsed,issued,returned,visible);
 if(!returned || issued-returned>1)$fatal(1,"no service");''')

    return inject


def sample(key,phase,old):
    root = pc.NEW if old else NEW/('phase'+str(phase))
    if not (root/TREE).exists():
        shutil.copytree((OLD if old else NEW)/TREE,root/TREE)

    def inject(tb):
        return stress(phase)(pc.wire(tb))

    save=not old and phase==1 and key=='star1600'
    if not (root/(key+'-pins.txt')).exists():
        pc.run(key,OUT=root,GAMES={key:pc.GAME},CARTS=pc.CARTS,seed=pc.scene,rom=lambda _:pc.ROM,
               buttons=0,pins_only=not save,adapt=inject,record_trace=True,extra_output='slots.txt')
    checkpoint_log=root/'checkpoint-vsim.log'
    if save and (not checkpoint_log.exists() or '# PASS cart SPI' not in checkpoint_log.read_text(errors='replace')):
        from loader_cart1102 import checkpoint
        checkpoint(OUT=root,CARTS=pc.CARTS,cart_name=TREE,scene=key)
    print(next(l for l in (root/(key+'-vsim.log')).read_text(errors='replace').splitlines() if l.startswith('# FILL')),flush=True)
    if old:
        pc.replay(key)
    else:
        from plan_cart1106 import fields
        print(pins(key,root),flush=True)
        pc.display(key,OUT=root,GAMES={key:pc.GAME},edition=1427)
        assert fields(key,OUT=root,edition=1427)==fields(key,OUT=pc.NEW,edition=1427)


def test(case):
    if case=='loader':
        from unittest.mock import patch
        import test_boards1364 as cs
        with patch.object(cs.cd,'TREE',TREE):
            cs.boot(FINAL,'m3')
            cs.boundary(FINAL)
            cs.guards(FINAL)
        return
    if case=='spi':
        return spi(NEW.name,family=TREE,base=OUT)
    key,source=case.split(':')
    assert source in ('ref','1','2')
    sample(key,2 if source=='2' else 1,source=='ref')


if __name__=='__main__':
    failed=[]
    for case in sys.argv[1:]:
        print('BEGIN',case,flush=True)
        try:
            test(case)
            print('PASS',case,flush=True)
        except Exception:
            traceback.print_exc()
            failed.append(case)
            if case.endswith(':ref') and not (pc.NEW/(case.split(':')[0]+'-pins.txt')).exists():
                break
    if failed:
        raise SystemExit(str(failed))
