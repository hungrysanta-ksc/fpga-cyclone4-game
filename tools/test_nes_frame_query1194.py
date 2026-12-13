# SPDX-License-Identifier: MIT
"""Exercise the frame wrapper's real generation, RAM arbitration and query path."""
import argparse
from pathlib import Path
import tempfile

from measure_nes_aperture1164 import ROOT, run_process
from test_nes_board1192 import QUESTA


def verify(board, output):
    output.mkdir(parents=True)
    modules = ("nes_native_planes165","nes_patch_rows181","nes_patch_capture181","nes_native_compact181",
               "nes_native_raster181","nes_native_frame201")
    with tempfile.TemporaryDirectory(prefix="frame1194-") as tmp:
        work=Path(tmp)
        sources=[board/(n+".sv") for n in modules]
        # Questa requires the inherited column address assignment after line_v's
        # declaration. Keep the assignment and declaration text identical.
        raster=board/"nes_native_raster181.sv"
        adapted=work/raster.name
        declaration=" assign column1187={line_v[10],line_v[4:0]};"
        text=raster.read_text()
        assert text.count(declaration)==1 and text.count(" reg [7:0] line_mask,normal_mask;")==1
        adapted.write_text(text.replace(declaration,"").replace(" reg [7:0] line_mask,normal_mask;",declaration+"\n reg [7:0] line_mask,normal_mask;"))
        sources[sources.index(raster)]=adapted
        run_process(QUESTA/"vlib.exe", ["work"], work, output/"library.log")
        run_process(QUESTA/"vlog.exe", ["-sv",*sources,
                    ROOT/"tests/nes-functional/frame_query1194_tb.sv"],work,output/"compile.log")
        log=run_process(QUESTA/"vsim.exe",["-c","frame_query1194_tb","-do","run -all;quit -f"],work,output/"sim.log")
        if "PASS1194 early frame port" not in log:
            raise ValueError("frame prefix verification failed")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("board",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    verify(a.board.resolve(),a.output.resolve())
