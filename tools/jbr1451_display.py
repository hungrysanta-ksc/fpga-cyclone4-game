# SPDX-License-Identifier: MIT
"""Replay native pins through capture, 2234 export and D0..D3 SPI. Retain raw payloads."""
from jbr1451_scene import OUT
import loader_cart1102 as spi
from test_cart1153 import boot

ROOT=OUT/'trial06'
SLOT=ROOT/'sim'
def loader():
    def adapt(tb):
        return tb.replace("restart();packet('h60,0,2+fast);","""restart();packet('h65,0,0);
   if(rx[1]!==8'hca || spi_failed)$fatal(1,"initial profile");
   packet('h60,0,2+fast);""")
    for name in ('trial06','trial07'):
        folder=OUT/name
        if (folder/'jbk').exists():
            boot(root=folder,name='jbk',profile=0xc8,size=1048576,adapt_boot=adapt)
            print('PASS',name,'bootstrap')

def generate():
    base=(spi.TESTS/'native_spi165_tb.sv').read_text()
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    if 'input wire snapshot_conflict' in (ROOT/'jbk/nes_native_frame201.sv').read_text():
        tb=tb.replace('.rom_fault(', ".snapshot_conflict(1'b0),.rom_fault(")
    preamble="""
 bit live,ss=1,sck,mosi;
 wire tx_valid,tx_ready,ack_valid,ack_ready,ack_accept,query_wire,sel,miso,fault,release_frame;
 wire [2:0] wire_kind;
 wire [12:0] wire_index;
 wire [95:0] tx_data;
 wire [15:0] ack_generation;
 wire [3:0] error;
 nes_native_export203 exporter(.clk(clk),.reset(reset),.enable(live),.start_permitted(1'b1),
  .discard_permitted(1'b1),.frame_owned(owned),.frame_generation(generation),
  .fine_receipt(1'b0),.clean_pages(8'd0),.chr_unchanged(1'b0),
  .query(query_wire),.query_kind(wire_kind),.query_index(wire_index),.query_generation(),
  .observe_state177(),.busy(),.*);
 wire selected;
 nes_native_spi165 sender(.clk(clk),.reset(reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),
  .source_start(1'b0),.source_release(1'b0),.phase(1'b0),.record_valid(tx_valid),.record_ready(tx_ready),.record_data(tx_data),.*);
 reg [7:0] tx[0:258],rx[0:258];reg trace_on=0; reg [15:0] token,crc;
 integer length,pos,wirebytes=0,fd,blocks=0,seen_maps=0;
 bit final_ack,got_end,got_commit;
"""+base[base.index(' function automatic [7:0] c8'):base.index(' always @(posedge clk)if(!reset&&av')].replace('190.476','90')
    tb=tb.replace(' nes_native_frame201 #',preamble+' nes_native_frame201 #')
    tb=tb.replace('.query(query),.query_kind(kind),.query_index(query_index),',
      ".query(live?query_wire:query),.query_kind(live?wire_kind:kind),.query_index(live?{1'b0,wire_index}:query_index),")
    tb=tb.replace('  $finish;',"""  if(!geometry_valid)$fatal(1,"geometry invalid");
  query=0;live=1;
  fork
   begin forever tick(); end
   begin
    while(!got_commit && blocks<128)begin
      request(8'hd0,0,0);transfer(8);status_check;
      if(rx[2][0])begin
        token={rx[3],rx[4]};length={rx[5][0],rx[6]};if(length<1||length>256)$fatal(1,"length");
        for(pos=0;pos<259;pos++)tx[pos]=0;tx[0]=8'hd1;transfer(length+3);
        crc=16'hffff;for(pos=1;pos<=length;pos++)crc=c16(crc,rx[pos]);
        if(crc!=={rx[length+1],rx[length+2]})$fatal(1,"block CRC %d",blocks);
        $write("WIRE ");for(pos=1;pos<=length;pos++)$write("%02x",rx[pos]);$display("");
        got_end=0;pos=1;
        while(pos<=length)begin
          integer k,idx;
          k=rx[pos]>>5;idx=((rx[pos]&31)<<8)|rx[pos+1];
          if(k==7&&idx==1)got_end=1;
          if(k==7&&idx==3)got_commit=1;
          if(k==0)begin
           if(idx!==(4096+seen_maps))$fatal(1,"group %d %d",seen_maps,idx);
           seen_maps+=4;
          end
          pos=pos+4+((k==0 || k==7)?8:k==3?5:width(k));
        end
        if(pos!=length+1)$fatal(1,"split");
        request(8'hd2,token,0);transfer(8);status_check;
        blocks++;
        if(got_end)begin request(8'hd3,generation,1);transfer(8);status_check;final_ack=1;end
      end
      if(fault||error)$fatal(1,"SPI failed %d %d",fault,error);
    end
    if(!got_commit || !final_ack || seen_maps!=((group_count*33+3)&~3))$fatal(1,"commit");
    $display("PASS checked D0 D1 D2 D3 %d blocks",blocks);$finish;
   end
   begin #11000000; $fatal(1,"timeout");end
  join""")
    (ROOT/'wire.sv').write_text(tb)
    return tb

def display():
    tb=generate()
    s=spi.run('replay-1451-jbk',ROOT/'jbk','replay1106',tb,
              'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201 nes_native_export203 nes_input_times1035 nes_native_spi165',
              OUT=ROOT,pins=SLOT/'jbk-pins.txt')
    assert 'owned=1 valid=1 errors=0000000 patcherr=00 rows=224' in s
    assert 'PASS checked D0 D1 D2 D3 ' in s
    print('PASS replay + SPI')
if __name__=='__main__':
    display()
    loader()
