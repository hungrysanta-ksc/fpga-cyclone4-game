# SPDX-License-Identifier: MIT
"""Replay unmodified PPU pins with the mirror's real copy and lookup path."""
import sys
from pathlib import Path
from prepare_fps1440 import ARM, OUT, PRIOR
from test_boards1338 import spi, change
from test_fps1439 import SCENE, PALACE
from test_fps1438 import SAVE

ROOT=OUT/'capture'
WALK=PRIOR/'walk'
MOVE='march3580'
FILES=('nes_native_planes165 nes_native_compact181 nes_native_raster181 '
       'nes_patch_rows181 nes_patch_capture181 nes_native_frame201 nes_checkpoint_memory')


def source(key):
    if key.startswith('ten'):
        assert not (PRIOR/'capture/ten-writes.txt').read_bytes().strip()
        return PRIOR/'capture',SAVE.read_bytes()[36+98*8:36+8290*8]
    folder=WALK if key==MOVE else PALACE
    data=(folder/(key+'.trace')).read_bytes().split(b'\n',1)[1]
    assert '# WRITE ' not in (folder/(key+'-vsim.log')).read_text(errors='replace')
    return folder,data[4384+12+8192:4384+12+8192+65536]


RAM="""wire blank;
 bit fill,held;
 bit [17:0] boot;
 wire [18:0] addr;
 wire [7:0] value;
 wire stable,we_n;
 reg [7:0] mem[0:65535];
 initial $readmemh("@HEX@",mem);
 nes_pattern256 mirror(.clk(clk),.reset(reset),.clear_mem(fill),.boot(boot),
   .live(1'b0),.rd(1'b0),.wr(1'b0),.slot(1'b1),.addr(physical_address[17:0]),
   .value(8'd0),.service(1'b0),.restore(1'b0),.offset(18'd0),.payload(8'd0),
   .ram_addr(addr),.we_n(we_n),.ram_q(mem[addr[15:0]]),.write_data(value),
   .held(held),.stable(stable),.blank_bg(blank),.read_addr(18'd0),.request(1'b0));
 integer copies=0;
 always @(posedge clk) if(!we_n && addr[18])begin
   if(value!==mem[addr[15:0]] || addr[15:0]!=copies)$fatal(1,"copy %d",copies);
   copies++;
 end
 """
LOAD="""// The fixture supplies restored low SRAM. Run the complete mark sweep,
  // then let the production writer rebuild all 64 KiB and its blank bits.
  fill=1; repeat(262144)begin tick();boot++;end
  fill=0;
  repeat(450000)begin if(stable)break;tick();end
  if(!stable || copies!=65536)$fatal(1,"incomplete mirror %d",copies);
  held=1;
  """


def replay(key):
    src,pattern=source(key)
    assert len(pattern)==65536
    pins=ROOT/(key+'-pins.txt')
    pins.write_bytes((src/pins.name).read_bytes())
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=change(tb,' nes_native_frame201 #',RAM.replace('@HEX@','chr.hex')+' nes_native_frame201 #')
    tb=change(tb,' dut(',' dut(.snapshot_conflict(1\'b0),.blank_bg(blank),')
    tb=change(tb,'repeat(17000)tick();',LOAD)
    log=spi.run('replay-1338-'+key,ARM/'cool','replay1106',tb,FILES,OUT=ROOT,pins=pins,chr_bytes=pattern)
    line=next(x for x in log.splitlines() if 'CAPTURE pins=' in x)
    print(key,line,flush=True)
    assert 'owned=1 valid=1 errors=0000000 patcherr=00 rows=224' in line
    if key==MOVE:
        assert 'groups=24 objects=22' in line


if __name__=='__main__':
    ROOT.mkdir(exist_ok=True)
    for key in sys.argv[1:] or [MOVE,SCENE]+[f'ten{i:02d}' for i in range(8)]:
        replay(key)
