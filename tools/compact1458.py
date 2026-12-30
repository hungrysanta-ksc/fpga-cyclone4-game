# SPDX-License-Identifier: MIT
"""Share the Mode-0 checkpoint return selector with the payload echo checker."""
from pathlib import Path
from prepare_boards1311 import edit


def apply(path_to_board):
    path = Path(path_to_board)/'nes_checkpoint_spi.sv'
    eol = '\r\n' if b'\r\n' in path.read_bytes() else '\n'
    pairs = ((
        """ wire [7:0] file_byte=(reading || masked_lane)?8'd0:stream_write[payload_lane*8+:8];
 wire [7:0] tx_byte=count==1?reply_flags:count==2?reply_index[15:8]:count==3?reply_index[7:0]:
                     count==12?tx_crc:reply_flags[2]?file_byte:
                     count==4?reply_battery:8'd0;""",
        """ // Mode 0, MSB first. The falling edge launches the bit used by the
 // next rising edge for MISO, TX CRC and the echo of the frozen word.
 wire [2:0] tx_pos=~bit_no;
 wire payload_bit=!reading && !masked_lane && stream_write[{payload_lane,tx_pos}];
 wire tx_next=count==1 ? reply_flags[tx_pos] :
              count[3:1]==3'd1 ? reply_index[{~count[0],tx_pos}] :
              count==12 ? tx_crc[tx_pos] :
              reply_flags[2] ? payload_bit : (count==4 && reply_battery[tx_pos]);"""),
         ("     tx_crc<=step_crc(tx_crc,tx_bit);",
          """     tx_crc<=step_crc(tx_crc,tx_bit);
     if(count>=4 && tx_bit!=di[1])echo_ok<=0;"""),
         ("        if(in_byte!=tx_byte)echo_ok<=0;\n", ""),
         ("tx_bit<=tx_byte[7-bit_no];", "tx_bit<=tx_next;"))
    edit(path, *((a.replace('\n',eol), b.replace('\n',eol)) for a,b in pairs))
    source = path.read_text()
    assert 'tx_byte' not in source and 'file_byte' not in source
    assert 'if(count>0 && count<12)begin' in source
    assert 'if(!sk[1] && last_sk && ours && count!=0 && count<=12)' in source
