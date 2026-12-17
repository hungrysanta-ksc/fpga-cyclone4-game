# SPDX-License-Identifier: MIT
"""Build the verifier on the archived, fitted MMC3 board; preserve all legacy endpoints."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
QUARTUS=Path("C:/altera_lite/25.1std/quartus/bin64")


def replace(path, changes):
    text=path.read_text()
    for old,new in changes:
        if text.count(old)!=1:
            raise ValueError((path,old))
        text=text.replace(old,new)
    path.write_bytes(text.encode())


def stage(src,dst,compact=False, e0_ram=False, boot_check=False):
    shutil.copytree(src,dst)
    rtl=ROOT/"src/nes/rtl"
    modules=("nes_map_bus1183.sv","nes_map_verify1182.sv")
    if compact:
        modules=("nes_map_bus1184.sv",)
    if e0_ram:
        modules+=("nes_e0_image1184.sv",)
        endpoint=dst/"nes_sink_spi165.sv"
        base=endpoint.read_text()
        first=base.index("    3:reply=snapshot[")
        last=base.index("    19:reply=status_crc;",first)
        replace(endpoint,[
            (base[first:last],"    "+",".join(map(str,range(3,19)))+":reply=frozen_byte;\n"),
            ("reg [135:0] snapshot;", """reg [135:128] snapshot;
 wire [7:0] frozen_byte;
 wire byte_step=!ss[1] && sck[1] && !prev_sck && bit_count==7;
 nes_e0_image1184 image(.clk(clk),.load(!reset && byte_step && byte_count==0),
   .accepted(accepted),.retired(retired),.ack(ack_work),.pos(byte_count[3:0]),
   .advance(byte_step),.value(frozen_byte));"""),
            ("snapshot[127:112]<=accepted;snapshot[111:96]<=retired;",""),
            ("for(j=0;j<12;j=j+1)snapshot[95-j*8-:8]<=ack_work[j*8+:8];","")])
    if boot_check:
        # Only a complete 8-byte command can retire. The complemented argument
        # immediately follows the immutable argument byte in that command.
        replace(dst/"nes_rom_spi.sv",[
            ("reg [7:0] shift,command,arg,arg_not,received_crc,tail,crc;",
             "reg arg_complement_ok;\n reg [7:0] shift,command,arg,received_crc,tail,crc;"),
            ("arg_not<=0;", "arg_complement_ok<=0;"),
            ("5:arg_not<=incoming;", "5:arg_complement_ok<=(incoming==~arg);"),
            ("arg_not==~arg;", "arg_complement_ok;"),
            ("arg_not!=~arg)", "!arg_complement_ok)")])
    qsf=dst/"board.qsf"
    for name in modules:
        shutil.copyfile(rtl/name,dst/name)
    with qsf.open("a") as fp:
        for name in modules:
            print("set_global_assignment -name SYSTEMVERILOG_FILE",name,file=fp)
    bus=dst/"nes_sink_bus165.sv"
    replace(bus,[
        ("module nes_sink_bus165(", "module nes_sink_bus165(input wire retired1183,input wire [7:0] op1183,input wire [15:0] gen1183,"),
        (" wire write_active=", """ wire verify_cmd=address==24'h00606c;
 wire verify_status=address==24'h00606d;
 wire verify_window=address[23:16]==8'h40 && address[10:9]!=2'b11 &&
                  (address[15:11]==5'h0c || address[15:11]==5'h0d || address[15:11]==5'h0e);
 wire [7:0] checked_status;
 nes_map_bus1183 verify_bus(.clk(clk),.reset(reset),.active(active),.stop(stop || fault),
    .retired(retired1183),.op(op1183),.generation(gen1183),
    .write_event(write_sync && !write_previous && read_previous),
    .addr(address_previous),.din(data_previous),.status(checked_status));
 wire write_active="""),
        ("&&!write_n&&control;", "&&!write_n&&(control||verify_cmd||verify_window);"),
        ("(control||rom_select||packet_select);","(control||rom_select||packet_select||verify_status);"),
        ("(dir&&(control||","(dir&&(verify_status||control||"),
        ("assign data_out=rom_select?", "assign data_out=verify_status?checked_status:rom_select?")])
    if compact:
        replace(bus,[("nes_map_bus1183 verify_bus","nes_map_bus1184 verify_bus")])
    replace(dst/"nes_sink_bridge165.sv",[("nes_sink_bus165 bus(","nes_sink_bus165 bus(.retired1183(tr_retired),.op1183(tr_op),.gen1183(tr_gen),")])
    return {name:hashlib.sha256((dst/name).read_bytes()).hexdigest()
            for name in (*modules,bus.name,"nes_sink_bridge165.sv","nes_sink_spi165.sv","nes_rom_spi.sv","board.qsf","sink-program.hex")}


def run(a):
    a.out.mkdir()
    with tempfile.TemporaryDirectory(prefix="nes-board1183-") as tmp:
        wd=Path(tmp)/"board"
        hashes=stage(a.inputs,wd,a.compact,a.e0_ram,a.boot_check)
        shutil.copytree(wd,a.out/"inputs")
        (a.out/"sources1183.json").write_text(json.dumps(hashes,indent=2))
        with (a.out/"compile1183.log").open("wb") as f:
            ret=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],cwd=wd,
                               stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        if (wd/"output_files").exists():
            shutil.copytree(wd/"output_files",a.out/"output_files")
    print("Quartus exit",ret.returncode,flush=True)
    return ret.returncode


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("inputs","out"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--compact",action="store_true")
    p.add_argument("--boot-check",action="store_true")
    p.add_argument("--e0-ram",action="store_true")
    raise SystemExit(run(p.parse_args()))
