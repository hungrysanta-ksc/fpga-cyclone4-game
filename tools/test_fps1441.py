# SPDX-License-Identifier: MIT
"""Capture actual post-start pins through the fitted mirror and compact path."""
from pathlib import Path
from prepare_fps1441 import OUT, SOURCES
from play_fps1441 import GAMES,rtl
from test_fps1440 import RAM, LOAD, FILES, spi, change
from guard_fps1440 import TB

ROOT=OUT/'capture'
N19=RAM.replace('[17:0] boot','[19:0] boot').replace('65535','262143').replace('[15:0]','[17:0]')
NLOAD=LOAD.replace('64 KiB','256 KiB').replace('262144','1048576').replace('450000','1800000').replace('65536','262144')

M5="""wire blank,stable,we_n;
 bit slot,begin_capture;
 wire [12:0] read_address;
 wire [18:0] addr;
 wire [7:0] value;
 reg [7:0] mem[0:8191];
 reg [7:0] q;
 initial $readmemh("chr.hex",mem);
 integer copies=0;
 always @(posedge clk)begin
   q<=mem[read_address];
   if(!we_n)begin
     if(addr[12:0]!=copies || value!==mem[copies])$fatal(1,"bad byte %d",copies);
     copies++;
   end
 end
 nes_chr_snapshot mirror(.clk(clk),.reset(reset),.slot(slot),.changed(1'b0),
  .changed_group(6'd0),.start(begin_capture),.collecting(1'b0),.discard(1'b0),
  .retire(1'b0),.start_gen(16'd1),.retire_gen(16'd0),
  .read_req(1'b0),.cancel(1'b0),.read_addr(18'd0),.read_gen(16'd0),
  .scan_addr(read_address),.scan_data(q),.we_n(we_n),.ram_addr(addr),.write_data(value),
  .can_start(stable),.blank_bg(blank),.bg_lookup(physical_address[12:4]),.ram_q(8'd0));
 """
MLOAD="""for(int i=0;i<100000;i++)begin
    if(stable)break;
    slot=(i%7)>1;tick();
  end
  if(!stable || copies!=8192)$fatal(1,"incomplete mirror %d",copies);
  begin_capture=1;tick();begin_capture=0;
  """

MONITOR="""integer changed_tags=0,events_seen=0,zero_events=0;
 always @(negedge clk) if(dut.fetch_event)begin
   automatic logic [63:0] before_ev=dut.fetch_data;
   automatic logic [63:0] after_ev=dut.compact_event;
   automatic int src={before_ev[63],before_ev[12:0]};
   automatic int dst={after_ev[63],after_ev[12:0]};
   automatic bit zero=1;
   events_seen++;
   if(before_ev[62:13]!==after_ev[62:13])$fatal(1,"metadata");
   for(int b=0;b<16;b++)begin
     if(mem[src*16+b]!==8'd0)zero=0;
     if(mem[src*16+b]!==mem[dst*16+b])$fatal(1,"graphics changed");
   end
   if(blank!==zero)$fatal(1,"wrong lookup %d",src);
   if(zero && !before_ev[49])zero_events++;
   if(src!=dst)begin
     if(before_ev[49] || before_ev[56] || before_ev[61] || !zero)$fatal(1,"excluded");
     changed_tags++;
   end
 end
 """

def replay(game):
    _,key=GAMES[game]
    tree=rtl.GAMES[game][1]
    board=OUT/tree/tree
    pins=OUT/'play'/(key+'-pins.txt')
    size=262144 if game=='dds2' else 8192
    pattern=(OUT/'play'/(key+'-gameplay.bin')).read_bytes()[1800:1800+size]
    raw=(OUT/'ref'/(game+GAMES[game][0])/'state').read_bytes().split(b'\n',1)[1]
    offset=4396+(8192 if game=='dds2' else 32768)
    assert len(pattern)==size and raw[offset:offset+size]==pattern
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    mem,load,files=(N19,NLOAD,FILES) if game=='dds2' else (M5,MLOAD,FILES.replace('nes_checkpoint_memory','nes_chr_snapshot'))
    prior=ROOT/'original'
    prior.mkdir(exist_ok=True)
    plain=change(tb,' dut('," dut(.snapshot_conflict(1'b0),")
    baseline=spi.run('replay-1338-'+key,SOURCES[tree],'replay1106',plain,
                     files.rsplit(' ',1)[0],OUT=prior,pins=pins)
    print(game,'baseline',next(l for l in baseline.splitlines() if 'CAPTURE pins=' in l),flush=True)
    tb=change(tb,' nes_native_frame201 #',mem.replace('@HEX@','chr.hex')+' nes_native_frame201 #')
    tb=change(tb,' dut('," dut(.snapshot_conflict(1'b0),.blank_bg(blank),")
    tb=change(tb,'repeat(17000)tick();',load)
    tb=change(tb,' task tick;',MONITOR+' task tick;')
    tb=change(tb,'  $finish;',"""  if(events_seen==0)$fatal(1,"no events");
  $display("CHECK events=%0d zero_bg=%0d folded=%0d",events_seen,zero_events,changed_tags);
  $finish;""")
    log=spi.run('replay-1338-'+key,board,'replay1106',tb,files,OUT=ROOT,pins=pins,chr_bytes=pattern)
    for l in log.splitlines():
        if 'CAPTURE pins=' in l or 'CHECK events=' in l:print(game,l,flush=True)
    assert 'owned=1 valid=1 errors=0000000 patcherr=00 rows=224' in log


def guard_n19():
    tb=TB.replace('bit [17:0] boot,addr,offset;', 'bit [19:0] boot;bit [17:0] addr,offset;')
    for a,b in [('65535','262143'),('[15:0]','[17:0]'),('700000','1900000'),
                ('repeat(262144)','repeat(1048576)'),('i<4096','i<16384'),
                ('65520','262128'),('4095','16383'),('4094','16382'),('#20000000','#100000000')]:
        tb=tb.replace(a,b)
    tb=change(tb,'check_tile(16382,1);','check_tile(16382,1);check_tile(8191,1);check_tile(4095,1);')
    spi.run('guard-n19r',OUT/'n19r/n19r','checks',tb,'nes_checkpoint_memory',OUT=ROOT)


if __name__=='__main__':
    ROOT.mkdir(exist_ok=True)
    for game in GAMES:
        replay(game)
    guard_n19()
    spi.run('guard-m5f',OUT/'m5f/m5f','checks',Path(__file__).with_name('guard_fps1441.sv').read_text(),'nes_chr_snapshot',OUT=ROOT)
