"""Prototype only. Exercise the large MMC5 state index and battery address on SPI."""
from play_cart1159 import OUT
import loader_cart1102 as spi

def width(tag,ram):
    board=OUT/'ports'/tag
    board.mkdir(parents=True,exist_ok=True)
    source=OUT.with_name('nes-cart1153')/'m5d'
    words=(22280-8192+262144+ram-8192)//8
    assert 32768<words<65536
    text=(source/'nes_checkpoint_spi.sv').read_text().replace('WORDS=9953',f'WORDS={words}')
    text=text.replace("{2'd0,stream_addr[14:1]}","stream_addr[16:1]")
    tb=(spi.TESTS/'ff3_spi_tb.sv').read_text().split(' initial if(LINK)')[0]
    if ram==16384:
        text=text.replace("[12:0] bat_addr","[13:0] bat_addr").replace("{3'b0,bat_addr}","{2'b0,bat_addr}").replace("index<8192","index<16384").replace('index[12:0]','index[13:0]')
        tb=tb.replace('[12:0] bat_addr','[13:0] bat_addr')
    (board/'nes_checkpoint_spi.sv').write_text(text)
    (board/'nes_run_observer134.sv').write_bytes((source/'nes_run_observer134.sv').read_bytes())
    tb+=r"""
 initial begin
  int idx;int late;
  logic [63:0] value;
  repeat(4)@(negedge clk);reset=0;
  paused=1;drained=1;packet(1,0,0);
  packet(8,@RAM@-1,8'haa);
  if(writes!=1 || bat_addr!=@RAM@-1 || bat_data!=8'haa)$fatal(1,"battery upper address");
  packet(8,@RAM@,8'h55);
  if(writes!=1)$fatal(1,"battery wrap");
  packet(3,0,0);sleeping=1;
  for(int i=0;i<8;i++)begin
   case(i)
   0:idx=1;1:idx=16383;2:idx=16384;3:idx=16385;4:idx=32767;5:idx=32768;6:idx=@WORDS@-1;7:idx=0;
   endcase
   value=64'h0102030405060708^idx;
   issue(0,idx,value);packet(0,0,0);
   if(rx[1][2]!==1 || rx[1][7]!==0 || {rx[2],rx[3]}!==idx[15:0])$fatal(1,"alias %d",idx);
   for(int k=0;k<8;k++)if(rx[4+k]!==value[8*k+:8])$fatal(1,"wrong lane");
   packet(5,idx^16384,value);packet(5,idx^32768,value);packet(5,idx,~value);
   if(acks!=i)$fatal(1,"alias accepted");
   packet(5,idx,value);
   if(acks!=i+1)$fatal(1,"SAVE ACK");
  end
  sleeping=0;packet(0,0,0);
  if(!rx[1][5] || rx[1][7])$fatal(1,"SAVE finish");
  packet(4,0,0);sleeping=1;issue(1,32768,0);
  packet(6,0,0);packet(6,32768,0,13,1);
  if(acks!=8)$fatal(1,"truncated index or CRC");
  reset=1;repeat(4)@(negedge clk);
  if(hold_core || stream_done || selected || dut.pending)$fatal(1,"partial STOP");
  reset=0;sleeping=0;packet(1,0,0);packet(4,0,0);sleeping=1;
  issue(1,@WORDS@-1,0);packet(6,@WORDS@-1,64'h0123456789abcdef);
  if(last_load!==64'h0123456789abcdef)$fatal(1,"tail load");
  late=acks;issue(1,@WORDS@,0);packet(0,0,0);
  if(!rx[1][7] || acks!=late)$fatal(1,"past end");
  $display("PASS wide SPI @WORDS@ words @RAM@ battery bytes, boundaries only");
  $finish;
 end
endmodule
""".replace('@RAM@',str(ram)).replace('@WORDS@',str(words))
    spi.run(tag+'-wide',board,'ff3_spi_tb',tb,'nes_checkpoint_spi nes_run_observer134',OUT=OUT)
if __name__=='__main__':
    for tag,ram in [('z2',16384),('gaiden',8192)]:
        try:width(tag,ram)
        except Exception:
            import traceback
            (OUT/'wide-error.log').write_text(traceback.format_exc())
            raise
