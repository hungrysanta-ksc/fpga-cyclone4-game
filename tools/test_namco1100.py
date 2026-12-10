"""Run both actual mapper 19 ROMs through the fitted 1099 RTL and capture geometry."""
from probe_namco1099 import GAMES,OUT as PRIOR,path
from prepare_namco1099 import BOARD
from test_fire1081 import boot
import zlib

OUT=PRIOR.with_name("nes-cart1100")

def run(key):
    raw=path(key).read_bytes()
    assert zlib.crc32(raw)==dict(san=0xbadff59e,you=0x390210b2)[key]
    size=(len(raw)-16)//2
    output=OUT/key
    output.mkdir(parents=True,exist_ok=True)
    def adapt(tb):
        tb=tb.replace("WORDS=2146","WORDS=1649").replace("nes_probe core(","nes_probe core(.half_size(1'b%d),"%int(size==131072))
        tb=tb.replace(".DEVICE_CHR(USE_M9K)",".CHR_RAM(0)").replace("pattern[0:131071]",f"pattern[0:{size-1}]")
        tb=tb.replace("pattern[pa[16:0]]",f"pattern[pa[{size.bit_length()-2}:0]]")
        tb=tb[:tb.index('reg [7:0] ram_image')]+tb[tb.index('reg previous_ce;'):]
        tb=tb.replace('if($countones(colors)>=2)begin','if(valid_capture && (field1060<=3 || $countones(colors)>=2))begin')
        tb=tb.replace('visible_fields++;','if($countones(colors)>=2)visible_fields++;')
        tb=tb[:tb.index('    $write("RAM ')]+tb[tb.index('   end\n  end\n  colors<=0;'):]
        tb=tb[:tb.index(' wait(visible_fields==3')]+'''
 wait(visible_fields>=2 || field1060==120);
 if(visible_fields<2)$fatal(1,"no opening");
 $display("PASS Fire Emblem harness N163 opening");
 $finish;
end
initial begin repeat(45000000)@(posedge clk);$fatal(1,"timeout");end
endmodule'''
        return tb
    # The common fixture stores PRG in a 512 KiB array. Leave unused bytes
    # outside the strapped physical range, never mirror missing ROM data.
    boot(BOARD,raw[:16+size]+bytes(524288-size)+raw[16+size:],output,adapt)

if __name__=="__main__":
    for k in GAMES:run(k)
