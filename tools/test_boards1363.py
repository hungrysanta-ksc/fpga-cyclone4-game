# SPDX-License-Identifier: MIT
"""Check cold BEGIN acceptance on every installed NES loader, including unobserved values."""
from audit_boards1363 import NAMES, PROBES, folder, sha
import loader_cart1102 as spi
import json,re

OUT=PROBES/'nes-window1363'

def simulate(*,include_release=True):
    OUT.mkdir(exist_ok=True)
    modules=[]
    instances=[]
    hashes={}
    names=NAMES+(['chrram_release'] if include_release else [])
    for i,k in enumerate(names):
        root=folder('chrram','release') if k=='chrram_release' else folder(k)
        f=root/'inputs/nes_rom_spi.sv'
        data=f.read_bytes()
        if not k.startswith('chrram'):assert data==(folder(k,'release')/'inputs/nes_rom_spi.sv').read_bytes()
        hashes[k]=sha(data)
        text=data.decode('latin1')
        assert text.count('module nes_rom_spi_check(')==1
        modules.append(text.replace('module nes_rom_spi_check(',f'module check_{k}('))
        instances.append(f"""check_{k} dut{i}(.mem_clk(clk),.reset(reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),
          .load_ready(1'b1),.loaded(1'b0),.run_enable(1'b0),.boot_fault(1'b0),.boot_error(4'd0),.loaded_bytes('0),
          .load_begin(started[{i}]),.fault(fault[{i}]),.check_ready(1'b0),.check_response(1'b0),
          .check_fault(1'b0),.check_response_address('0),.check_data(8'd0));""")
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    packet=bus[bus.index(' byte rx'):bus.index(' task automatic status')]
    tb="""`timescale 1ns/1ps
module begin1363;
 bit clk,reset=1,ss=1,sck,mosi,miso;
 always #3 clk=!clk;
 localparam integer N="""+str(len(names))+""";
 wire [N-1:0] started,fault;
 reg [N-1:0] seen;
 always @(posedge clk)
   if(reset) seen<=0;
   else begin
    if(|(seen & started))$fatal(1,"duplicate start");
    seen<=seen|started;
   end
"""+'\n'.join(instances)+packet+"""
 initial begin
  for(int a=0;a<256;a++)begin
   reset=1;#120;reset=0;#240;
   packet('h60,0,a);#1800;
   if((seen^fault)!=={N{1'b1}})$fatal(1,"ambiguous %h %h %h",a,seen,fault);
   $display("ARG %0d %h",a,seen);
  end
  $display("PASS BEGIN sweep");$finish;
 end
endmodule
"""
    log=spi.run('begin',OUT,'begin1363','\n'.join(modules+[tb]),'',OUT=OUT)
    masks={int(k):int(v,16) for k,v in re.findall(r'# ARG (\d+) ([0-9a-fA-F]+)',log)}
    assert set(masks)==set(range(256))
    result={}
    for i,k in enumerate(names):
        allowed=[a for a,v in masks.items() if v&(1<<i)]
        assert allowed, k
        result[k]=dict(sha256=hashes[k],arguments=allowed)
    (OUT/'begin.json').write_text(json.dumps(result,indent=2))
    print('PASS',len(names)*256,'cold BEGIN transactions')

def offsets():
    # Address comparison only. Hold old loaders in RECEIVE with identical
    # payload offsets. Do not assert that their length checks are interchangeable.
    rtl=[]
    inst=[]
    for k,config in [('s1u',".s1_small(small_mode)"),('cdx',".cd(1'b1),.bank_mask(2'd0),.short_prg(1'b0)")]:
        f=folder(k)/'inputs/nes_rom_loader.sv'
        assert f.read_bytes()==(folder(k,'release')/'inputs/nes_rom_loader.sv').read_bytes()
        text=f.read_text()
        assert 'RECEIVE=1,' in text and 'phase[RECEIVE] && load_valid' in text
        rtl.append(text.replace('module nes_rom_loader #',f'module addr_{k} #'))
        inst.append(f"""addr_{k} {k}(.mem_clk(clk),.reset(reset),{config},.load_begin(1'b0),
            .load_chr32(1'b0),.load_valid(1'b1),.load_data(off[7:0]),.load_end(1'b0),.start(1'b0),
            .stop(1'b0),.commands_blocked(1'b0));""")
    tb="""`timescale 1ns/1ps
module route1363;
 bit clk,reset=1,small_mode;
 integer off;
 logic [21:0] phys,addr;
 bit chip,lane;
"""+'\n'.join(inst)+"""
 initial begin
  repeat(5)begin #3;clk=1;#3;clk=0;end
  reset=0;
  repeat(5)begin #3;clk=1;#3;clk=0;end
  force cdx.phase=9'd2;force s1u.phase=9'd2;
  force cdx.loaded_bytes=off[19:0];force s1u.loaded_bytes=off[19:0];
  for(int n=0;n<2;n++)begin
   small_mode=n;
   for(off=0;off<(n?'h28000:'h40000);off++)begin
    #3;clk=1;#3;clk=0;
    if(s1u.total!==(n?'h28000:'h40000) || cdx.total!=='h40000)$fatal(1,"length");
    if(off<'h20000)begin
     phys=off;addr=off>>2;chip=off[1];lane=off[0];
    end else begin
     phys='h200000+off-'h20000;
     addr=((phys>>4)<<2)+((off>>1)&3);chip=off[0];lane=off[3];
    end
    if({cdx.byte_address,cdx.load_address,cdx.chip,cdx.lane}!=={phys,addr,chip,lane} ||
       {s1u.byte_address,s1u.load_address,s1u.chip,s1u.lane}!=={phys,addr,chip,lane})
      $fatal(1,"mismatch %d %h",n,off);
   end
   $display("PASS paired offsets=%0d",off);
  end
  $finish;
 end
endmodule
"""
    log=spi.run('route',OUT,'route1363','\n'.join(rtl+[tb]),'',OUT=OUT)
    assert re.findall(r'# PASS paired offsets=(\d+)',log)==['262144','163840']
    print('PASS 425984 address, chip and lane pairs')

if __name__=='__main__':
    simulate()
    offsets()
