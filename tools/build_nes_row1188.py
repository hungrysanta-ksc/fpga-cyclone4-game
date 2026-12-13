# SPDX-License-Identifier: MIT
"""Stage the shared collector port on the complete 1187 board."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
from build_nes_verify1183 import ROOT, QUARTUS, replace


def stage(src, dst):
    shutil.copytree(src, dst)
    for mod in ("nes_capture_port1188", "nes_row_scan1188"):
        shutil.copy(ROOT / "src/nes/rtl" / (mod+".sv"), dst)
        with (dst/"board.qsf").open("a") as f:
            print("set_global_assignment -name SYSTEMVERILOG_FILE", mod+".sv", file=f)
    def edit(name, *pairs):
        replace(dst/(name+".sv"), pairs)
    before="output wire cell_we,output wire [10:0] cell_addr,"
    inputs="output wire port_available,input wire cell_we,input wire [10:0] cell_addr,"
    link=".cell_we(cell_we),"
    for mod in ("nes_native_compact181","nes_native_frame201","nes_native_capture201","nes_live_joint"):
        pairs=[(before, inputs)]
        if mod in ("nes_native_frame201","nes_live_joint"):
            pairs.append((link,".port_available(port_available),"+link))
        edit(mod,*pairs)
    edit("nes_native_compact181",
         ("assign cell_we=copy_busy && !reset && !release_scene;","assign port_available=!reset && !release_scene && !starting && !active && !copy_busy && !query;"),
         ("assign cell_addr=copy_base+copy_column;assign raw_cell=previous_value;","assign raw_cell=map_q;"),
         ("map_q<=maps[owned ?", "map_q<=maps[cell_we && port_available ? cell_addr : owned ?"))
    edit("fxpak_nes_screen137_top",("wire cell_we;","wire cell_we,port_available;"),
         ("core("+link,"core(.port_available(port_available),"+link),
         ("sink("+link,"sink(.port_available(port_available),"+link))
    edit("nes_sink_bridge165",(before.replace("output","input"),"input wire port_available,"+before),
         (link,".source_alive(held && eligible && !cap_begin1187),.source_gen(snap_gen),.port_available(port_available),"+link),
         (".snapshot_rejected(bad_sync[1] ||", ".fatal_binding(bad_sync[1]),.snapshot_rejected(bad_sync[1] ||"))
    old=(dst/"nes_row_cart1187.sv").read_text()
    a=old.index(" nes_row_scan1187 scanner")
    b=old.index(" // The external",a)
    edit("nes_row_cart1187",
         ("input wire raw_clk,cell_we,input wire [10:0] cell_addr,","input wire raw_clk,source_alive,port_available,fatal_binding,input wire [15:0] source_gen,output wire cell_we,output wire [10:0] cell_addr,"),
         (' (* ramstyle="M9K" *) reg [15:0] cells[0:1055];',''),
         ("reg [15:0] cq;","wire [15:0] cq;"),
         ("   if(cell_we && cell_addr<1056)cells[cell_addr]<=raw_cell;",""),
         (" always @(posedge clk)cq<=cells[ci];",""),
         (old[a:b],""" wire cell_want,cell_ready,cell_error,last_cell,cells_closed;
 wire invalid_source=!cells_closed && (snapshot_rejected || !snapshot_valid || snapshot_gen!=owner);
 wire conflict=plan_valid && plan_gen!=owner && plan_gen[0]==owner[0];
 nes_capture_port1188 port(.clk(clk),.raw_clk(raw_clk),.reset(reset_path),.want(cell_want),
   .index(ci),.gen(owner),.ready(cell_ready),.error(cell_error),.word(cq),
   .borrow(cell_we),.borrowed_addr(cell_addr),.available(port_available),.alive(source_alive),
   .raw_gen(source_gen),.ram_q(raw_cell));
 nes_row_scan1188 scanner(.clk(clk),.reset(reset_path),.stop(state==RECOVER),
   .start(start),.full_seed(state==RECOVER),.commit_mask(state==COMMIT && idx==count),
   .bank(owner[0]),.groups(groups),.first_column(columns[gid]),.group_id(gid),.cell_index(ci),
   .cell_word(cq),.cell_want(cell_want),.cell_ready(cell_ready),.cell_error(cell_error),
   .cells_closed(cells_closed),.last_cell(last_cell),.request(req),.grant(scan_grant),
   .address(source_addr),.data(read_byte),.valid(change),.take(take),.offset(at),
   .value(val),.done(done),.bad(bad));
"""),
         ("released=snapshot_valid && snapshot_gen==owner && done", "released=!reset_path && !fatal_binding && !conflict && cells_closed && done"),
         ("snapshot_rejected || !snapshot_valid || snapshot_gen!=owner || bad","fatal_binding || conflict || invalid_source || bad"),
         ("snapshot_rejected || !snapshot_valid || snapshot_gen!=owner || idx>=count","fatal_binding || conflict || invalid_source || idx>=count"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    args.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="row1188-") as temp:
        wd=Path(temp)/"board"
        stage(args.source,wd)
        shutil.copytree(wd,args.out/"inputs")
        with (args.out/"compile.log").open("wb") as log:
            rc=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],
                cwd=wd,stdout=log,stderr=subprocess.STDOUT).returncode
        if (wd/"output_files").exists():
            shutil.copytree(wd/"output_files",args.out/"output_files")
        raise SystemExit(rc)
