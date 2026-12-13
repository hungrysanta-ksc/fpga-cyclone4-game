# SPDX-License-Identifier: MIT
"""Specialize the single board journal at the actual row/receipt boundary."""
from pathlib import Path
import sys
from build_nes_paced1216 import borrow,build,replace


def compact(b):
    borrow(b)
    # A 128-byte row cannot fill a 128-entry journal before byte 127.
    # Thus count==127 && different never closes a shorter interval.
    # Retain the general path for other configurations.
    replace(b/"nes_split1204.sv",[
        ("if(pos!=first)begin pos<=pos-1'b1;state<=FETCH;end",
         """if(ROW_MODE ? |pos[6:0] : pos!=first)begin
       if(ROW_MODE)pos[6:0]<=pos[6:0]-1'b1;
       else pos<=pos-1'b1;
       state<=FETCH;
     end"""),
        ("else if(&last)state<=DRAIN;","""else if(ROW_MODE ? &pos[11:7] : &last)state<=DRAIN;
     else if(ROW_MODE)begin
       pos[11:7]<=pos[11:7]+1'b1;backwards<=0;state<=FETCH;
     end"""),
        ("if(&pos || (ROW_MODE && &pos[6:0]) || (different && count==127))begin",
         "if(ROW_MODE ? &pos[6:0] : (&pos || (different && count==127)))begin"),
        ("end else begin pos<=pos+1'b1;state<=FETCH;end",
         """end else begin
         if(ROW_MODE)pos[6:0]<=pos[6:0]+1'b1;
         else pos<=pos+1'b1;
         state<=FETCH;
       end""")])
    # Outstanding depth is at most 128, even while draining a cold bank.
    # Keep absolute indices for the descriptor and warm overflow detector.
    # Compare echo on each write, not just at commit. The owner comparison
    # remains independent of the frozen generation register.
    replace(b/"nes_window1207.sv",[
        ("gen,prior[0:1],echo;","gen,prior[0:1];"),
        (" reg echo_bank;",""),
        ("wire [12:0] pending=tail-head;","wire [7:0] pending=tail[7:0]-head[7:0];"),
        ("receipt && echoed==15 && echo==gen && echo_bank==target","receipt && echoed==15"),
        ("ack_ticket({16'd0,echo})","ack_ticket({16'd0,gen})"),
        ("ack_bank(echo_bank)","ack_bank(target)"),
        ("0:echo[7:0]<=din;","0:if(din!=gen[7:0])invalid<=1;"),
        ("1:echo[15:8]<=din;","1:if(din!=gen[15:8])invalid<=1;"),
        ("2:begin echo_bank<=din[0];if(|din[7:1])invalid<=1;end",
         "2:if(din!={7'd0,target})invalid<=1;")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),compact))
