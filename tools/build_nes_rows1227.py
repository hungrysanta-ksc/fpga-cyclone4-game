# SPDX-License-Identifier: MIT
"""Emit 20 complete row records during capture. Counts remain late."""
from pathlib import Path
import sys
from build_nes_game1223 import stage as prior, replace, build


def stage(b):
    prior(b)
    replace(b/"nes_native_frame201.sv", [
        ("joining && query_kind==0 &&", "joining && query_kind<=1 &&")])
    replace(b/"nes_native_compact181.sv", [
        ("active && query_kind==0 && !commit_row", "active && query_kind<=1 && !commit_row"),
        ("maps[borrow ? query_address : owned ?", "maps[(borrow || owned) ?"),
        ("if(query && !owned && query_kind==0)", "if(query && !owned && query_kind<=1)"),
        ("hit<=borrow && errors==0 && group_count>1 &&\n          query_address<copy_base;",
         "hit<=borrow && errors==0 && (query_kind==1 ? query_address<row_count :\n"
         "          (group_count>1 && query_address<copy_base));")])
    replace(b/"nes_native_export203.sv", [
        ("reg deferred;", "reg deferred,prefixed;"),
        ("if(reset)begin deferred<=0;", "if(reset)begin prefixed<=0;deferred<=0;"),
        ("HEADER:if(tx_ready)state<=ASK;", "HEADER:if(tx_ready)begin prefixed<=0;state<=ASK;end"),
        ("state==COUNTS && !records ?", "state==COUNTS && records==(prefixed?160:0) ?"),
        ("1,4:limit=224;", "1:limit=deferred ? (row_count<160 ? row_count : 160) : 224;4:limit=224;"),
        ("if(query_kind==7)begin\n     tx_data", """if(deferred && query_kind==1)
     tx_data[76:64]={5'd1,query_index[7:0]}; // exclusive end, checked by receiver
    else if(query_kind==7)begin
     tx_data"""),
        ("query_kind<=1;query_index<=0;deferred<=0;", "query_kind<=1;query_index<=prefixed?160:0;deferred<=0;"),
        ("ASK:if(omit)begin\n      if(frame_owned)state<=COUNTS;", """ASK:if(deferred && query_kind==1)begin
      if(query_index==160)begin query_kind<=0;query_index<=0;end
      else if(query_index<limit)state<=REPLY;
    end else if(omit)begin
      if(frame_owned)state<=COUNTS;
      else if(!prefixed)begin prefixed<=1;query_kind<=1;end""")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
