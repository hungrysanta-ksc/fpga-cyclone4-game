# SPDX-License-Identifier: MIT
"""Count real D1 lengths with identical query inputs and the fitted SPI formatter."""
from pathlib import Path
from prepare_fps1443 import OUT,SOURCES
from loader_cart1102 import run
from plan_cart1106 import fields
import json,re

def test(key,side):
    path=OUT/side
    groups,rows,objects,exc,ras,pal,_,raw=parts=fields(key,OUT=path,edition=1338)
    assert len(groups)%33==0 and len(rows)==224 and not exc and len(pal)==32 and len(raw)==256
    pins=path/(key+'.mem')
    pins.write_text(''.join(f'@{k*2048:x}\n'+''.join(f'{word:016x}\n' for word in data)
                     for k,data in enumerate(parts) if data))
    src=Path('tests/nes-functional/spi1277_tb.sv').read_text()
    proto=src[src.index(' function automatic'):src.index(' initial begin')]
    proto=proto.replace("clear_tx(op);","clear_tx(op);if(op=='hd2){tx[2],tx[3]}=block_id;")
    tb=src[:src.index(' nes_sink_spi165')].replace('bit aw,ap,valid;', 'bit aw,ap;wire valid;').replace('bit [95:0] rec','wire [95:0] rec').replace('sels?ms:selp?mp:seli?mi:1\'bz','mi')
    tb+=src[src.index(' nes_native_spi165'):src.index(' logic finished')]
    tb+=src[src.index(' integer halfperiod'):src.index(' always @(negedge clk)')]
    tb+="""
 integer block_id=0,bytes_d1=0,n;
 logic [63:0] mem[0:16383],data;
 wire query; bit response;
 wire [2:0] kind; wire [12:0] idx;
 wire [3:0] err;
 always @(posedge clk)begin response<=query;data<=mem[{kind,idx[10:0]}];end
 nes_native_export203 exp(.clk(clk),.reset(reset),.enable(1'b1),.start_permitted(1'b1),.discard_permitted(1'b1),
 .frame_owned(1'b1),.geometry_valid(1'b1),.frame_generation(16'd1),.fine_receipt(1'b0),.clean_pages(8'd0),
 .chr_unchanged(1'b0),.patch_count(3'd1),.row_count(8'd224),.object_count(8'd@O@),.exception_count(8'd0),
 .group_count(6'd@G@),.palette_count(6'd1),.query(query),.query_kind(kind),.query_index(idx),
 .response(response),.hit(1'b1),.data(data),.tx_valid(valid),.tx_ready(rr),.tx_data(rec),
 .ack_valid(1'b0),.ack_accept(1'b0),.ack_generation(16'd0),.error(err));
""".replace('@O@',str(len(objects))).replace('@G@',str(len(groups)//33))
    tb+=proto+"""
 initial begin
  $readmemh("pins.txt",mem);
  halfperiod=95238;skew=1200;#2000000;reset=0;
  forever begin
    bit last;
    wait(source.available);
    last=source.terminal && source.held==0 && !source.cells && exp.state==8;
    control('hd0);n={rx[5][0],rx[6]};
    if(!rx[2][0] || n!=source.public_size || n>256 || n==0)$fatal(1,"size %d",n);
    clear_tx('hd1);xfer(n+3,0);crc='hffff;
    for(int i=1;i<=n;i++)crc=c16(crc,rx[i]);
    if({rx[n+1],rx[n+2]}!==crc)$fatal(1,"crc");
    control('hd2);block_id++;bytes_d1+=n;
    if(fi || err || block_id>64)$fatal(1,"protocol");
    if(last)begin $display("PASS wire blocks=%0d bytes=%0d",block_id,bytes_d1);$finish;end
  end
 end
 initial begin repeat(2000000)@(posedge clk);$fatal(1,"timeout %d %d",exp.state,block_id);end
endmodule
"""
    tree='m5f' if key=='boss' else 'diag'
    log=run('wire-'+key,SOURCES[tree] if side=='before' else OUT/tree/tree,'spi1277_tb',tb,
            'nes_native_spi165 nes_native_export203 nes_input_times1035 nes_geometry_sender653',OUT=path,pins=pins)
    count,length=map(int,re.search(r'PASS wire blocks=(\d+) bytes=(\d+)',log).groups())
    print(key,side,count,length,flush=True)
    return dict(blocks=count,D1_payload=length)

if __name__=='__main__':
    report={key:{side:test(key,side) for side in ('before','after')} for key in ('boss','item0')}
    (OUT/'wire.json').write_text(json.dumps(report,indent=2)+'\n')
