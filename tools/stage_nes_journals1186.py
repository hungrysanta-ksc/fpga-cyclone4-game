# SPDX-License-Identifier: MIT
"""Adapt the 1185 scanner to registered M9K outputs, including first commit word."""
from build_nes_verify1183 import replace


def register_reads(path):
    replace(path,[
        (" reg committing;"," reg primed,committing;"),
        ("reg [19:0] changes[0:127], expectations[0:127];",
         '(* ramstyle="M9K" *) reg [19:0] changes[0:127], expectations[0:127];'),
        ("assign change=changes[index];\n assign expected=expectations[count[6:0]-7'd1-index];",
         """
 reg [19:0] actual_q,expected_q;
 wire [6:0] next_read=committing ? commit_index+{6'd0,primed && grant} : window_address[7:1];
 always @(posedge clk)begin
   actual_q<=changes[next_read];
   expected_q<=expectations[count[6:0]-7'd1-next_read];
   primed<=committing;
 end
 assign change=actual_q;
 assign expected=expected_q;"""),
        ("history_write=committing && grant","history_write=committing && primed && grant"),
        ("if(grant)begin\n    if({1'b0,commit_index}", "if(grant && primed)begin\n    if({1'b0,commit_index}"),
        (" always @(posedge clk)begin\n  if(window_address[10])begin",
         """ reg [10:0] port_q;
 always @(posedge clk)begin
  port_q<=window_address;
  if(port_q[10])begin"""),
        ("case(window_address[9:0])","case(port_q[9:0])"),
        ("{1'b0,index}>=count","{1'b0,port_q[7:1]}>=count"),
        ("else case(window_address[9:8])","else case(port_q[9:8])"),
        ("read_data<=window_address[0]?{4'b0,change","read_data<=port_q[0]?{4'b0,change"),
        ("read_data<=window_address[0]?{4'b0,expected","read_data<=port_q[0]?{4'b0,expected")])
