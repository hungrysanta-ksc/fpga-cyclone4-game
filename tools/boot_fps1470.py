# SPDX-License-Identifier: MIT
"""Reduce EX5 boot fanout without changing the command or response edge."""
from play_fps1470 import OUT
from shutil import copytree
from prepare_boards1311 import edit


def prepare():
    root=OUT/'boot/ex5'
    copytree(OUT/'epoch/ex5',root)
    f=root/'nes_rom_spi.sv'
    s=f.read_text()
    assert 'if(reset)begin ours<=0;' in s
    assert "if(pending && pending_command==4'h7)check_request_tag<=check_next;" in s
    edit(f,('assign spi_selected=!reset && !SPI_SS && ours;', 'assign spi_selected=!SPI_SS && ours;'),
         ('assign check_address=check_next;', '''// On CHECK_READ the tag and request are registered together.
 // The reader only consumes this bus when check_request is asserted.
 assign check_address=check_request_tag;'''),
         ('reg arg_write;', '''reg arg_write;
 reg [2:0] offset_write1470;
 always @(posedge mem_clk or posedge reset)
  if(reset)offset_write1470<=0;
  else if(ss_sync[1])offset_write1470<=0;
  else if(sck_sync[1] && !sck_previous)
    offset_write1470<={3{bit_count==6}} & {byte_count==1,byte_count==2,byte_count==3};'''),
         ("if(byte_count>=1 && byte_count<=7)snapshot<={snapshot[54:0],1'b0};",
          """// The shift register is unobservable before command completion
    // and after byte seven. Reload the coherent value at the original edge.
    snapshot<={snapshot[54:0],1'b0};
    if(offset_write1470[2])offset[23:16]<=incoming;
    if(offset_write1470[1])offset[15:8]<=incoming;
    if(offset_write1470[0])offset[7:0]<=incoming;"""),
         ('      1:offset[23:16]<=incoming;2:offset[15:8]<=incoming;3:offset[7:0]<=incoming;',''))
    assert s.count('snapshot')==6 or all('snapshot' not in l or any(v in l for v in
        ['snapshot<=','snapshot[55]', 'reg [55:0] snapshot','//']) for l in s.splitlines())


if __name__=='__main__':prepare()
