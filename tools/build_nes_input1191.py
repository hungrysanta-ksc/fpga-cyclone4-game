# SPDX-License-Identifier: MIT
"""Stage a shared external row/TX scratch port and run one full-board Lite flow."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
from build_nes_verify1183 import ROOT, QUARTUS, replace


def stage(source, destination, mailbox_sdc):
    shutil.copytree(source, destination)
    shutil.copy(ROOT/"src/nes/rtl/nes_native_queue1191.sv", destination)
    replace(destination/"board.qsf", [("SYSTEMVERILOG_FILE nes_native_queue1190.sv",
                                       "SYSTEMVERILOG_FILE nes_native_queue1191.sv")])
    outward = ("output wire qmem_req,qmem_we,output wire [12:0] qmem_addr,"
               "output wire [7:0] qmem_wdata,input wire [7:0] qmem_rdata,input wire qmem_done,")
    inward = ("input wire qmem_req,qmem_we,input wire [12:0] qmem_addr,"
              "input wire [7:0] qmem_wdata,output wire [7:0] qmem_rdata,output wire qmem_done,")
    pins = (".qmem_req(qmem_req),.qmem_we(qmem_we),.qmem_addr(qmem_addr),"
            ".qmem_wdata(qmem_wdata),.qmem_rdata(qmem_rdata),.qmem_done(qmem_done),")
    replace(destination/"nes_live_joint.sv", [
        ("module nes_live_joint(", "module nes_live_joint("+outward),
        ("nes_native_queue1190 native_records(", "wire scratch_fault1191;\nnes_native_queue1191 native_records("+pins+".qmem_fault(scratch_fault1191),"),
        ("nes_native_spi165 native_spi(", "nes_native_spi165 native_spi(.storage_fault(scratch_fault1191),")])
    replace(destination/"nes_native_spi165.sv", [
        ("module nes_native_spi165(", "module nes_native_spi165(input wire storage_fault,"),
        ("   ss<={ss[0],SPI_SS};", "   if(storage_fault)fault<=1;\n   ss<={ss[0],SPI_SS};")])
    replace(destination/"fxpak_nes_screen137_top.sv", [
        ("nes_live_joint core(", "wire qmem_req,qmem_we,qmem_done;wire [12:0] qmem_addr;"
         "wire [7:0] qmem_wdata,qmem_rdata;\n nes_live_joint core("+pins),
        ("nes_sink_bridge165 sink(", "nes_sink_bridge165 sink("+pins)])
    replace(destination/"nes_sink_bridge165.sv", [
        ("module nes_sink_bridge165(", "module nes_sink_bridge165("+inward),
        ("nes_row_cart1187 delta(", "nes_row_cart1187 delta("+pins)])
    replace(destination/"nes_row_cart1187.sv", [
        ("module nes_row_cart1187(", "module nes_row_cart1187("+inward),
        (" assign scan_grant=", " assign qmem_done=mem_done && mem_client==6;\n"
         " assign qmem_rdata=ram_data;\n assign scan_grant="),
        ("     end else if(commit_req)", """     end else if(qmem_req)begin
       mem_client<=6;writing<=qmem_we;ma<={3'b110,qmem_addr};md<=qmem_wdata;mem_phase<=1;
     end else if(commit_req)""")])
    # The raw/host crossing is once again the original mailbox in a new hierarchy.
    # Restore its exact path rules and keep all unrelated constraints verbatim.
    for name in ("cdc181.sdc", "cdc576.sdc"):
        original=(mailbox_sdc/name).read_text()
        if not "nes_native_mailbox165:native_records|" in original:
            raise ValueError(f"Missing original mailbox constraints in {name}")
        stripped="".join(line for line in original.splitlines(True)
                         if "nes_native_mailbox165:native_records|" not in line)
        if (destination/name).read_text()!=stripped:
            raise ValueError(f"Unexpected unrelated changes in {name}")
        (destination/name).write_bytes(original.replace("nes_native_mailbox165:native_records|",
            "nes_native_queue1191:native_records|nes_native_mailbox165:cdc|").encode())
    sdc=destination/"board.sdc"
    sdc.write_bytes("".join(line for line in sdc.read_text().splitlines(True)
                            if "nes_native_queue1190:native_records|" not in line).encode())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("mailbox_sdc",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    args.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="input1191-") as temp:
        board=Path(temp)/"board"
        stage(args.source,board,args.mailbox_sdc)
        shutil.copytree(board,args.out/"inputs")
        with (args.out/"compile.log").open("wb") as log:
            rc=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],
                              cwd=board,stdout=log,stderr=subprocess.STDOUT).returncode
        if (board/"output_files").is_dir():
            shutil.copytree(board/"output_files",args.out/"output_files")
        raise SystemExit(rc)
