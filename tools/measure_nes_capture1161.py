"""Replay the unchanged 1160 collector around its next PPU capture boundary."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from loader_cart1102 import TESTS, run

PERIOD = 262 * 341 * 4
SCRUB = 16384
INPUTS = {"gaiden": "gaiden30-pins.txt", "z2": "z230-pins.txt"}
MODULES = ("nes_native_planes165 nes_native_compact181 nes_native_raster181 "
           "nes_patch_rows181 nes_patch_capture181 nes_native_frame201")
SOURCE = re.compile(r"^# SOURCE (\d+) (\d+) ([01]) ([01]) ([01])$", re.M)
CAPTURE = re.compile(r"^# CAPTURE_READY (\d+) (\d+) ([01])$", re.M)


def bench(release_lead):
    original = (TESTS / "replay1106.sv").read_text()
    template = original.replace("dut(", "dut(.snapshot_conflict(1'b0),"
                                ".capture_begin(capture_begin),")
    template = template.replace(".release_frame(1'b0)", ".release_frame(release_frame)")
    template = template.replace(" bit clk,", " wire capture_begin;\n bit release_frame;\n bit clk,", 1)
    begin = template.index(" task tick;")
    replay = template[template.index('  f=$fopen('):template.index('  repeat(500)tick();')]
    replay = replay.replace("@PINS@", "pins.txt").replace("@CLIP@", "0")
    return template[:begin] + f"""
 localparam PERIOD = {PERIOD};
 localparam RELEASE_LEAD = {release_lead};
 integer cycle=0, first=0, opportunities=0, starts=0, ready=0;
 integer f,n,gap,count=0,replay_base;
 bit had_owner;
 logic [351:0] v;
 logic [8:0] y,x;
 logic [5:0] rgb;
 task tick;
    #5;
    cycle++;
    release_frame = first!=0 && cycle==first+PERIOD-RELEASE_LEAD;
    clk=1;
    #5;clk=0;
 endtask
 always @(posedge clk) begin
    if (!reset && ppu_ce && scanline==7 && dot==257) begin
       opportunities++;
       if(opportunities==1)first=cycle;
       if(cycle!=first+(opportunities-1)*PERIOD)$fatal(1,"phase drift");
       if(capture_begin)starts++;
       $display("SOURCE %0d %0d %b %b %b", opportunities,cycle,capture_begin,initialized,owned);
    end
    if(!reset && !had_owner && owned)begin
       ready++;
       $display("CAPTURE_READY %0d %0d %b",generation,cycle,geometry_valid);
       if(!geometry_valid || errors!=0 || patch_errors!=0)$fatal(1,"invalid capture");
    end
    had_owner<=owned;
 end
 initial begin
    tick();tick();reset=0;repeat(17000)tick();
    if(!initialized)$fatal(1,"uninitialized");
    replay_base=cycle;
    repeat(2)begin
{replay}
       $fclose(f);
       repeat(500)tick();
       if(opportunities==1)begin
          if(cycle>=first+PERIOD-RELEASE_LEAD)$fatal(1,"fixture overlaps return");
          while(cycle<replay_base+PERIOD)tick();
       end
    end
    if(opportunities!=2 || starts!=ready || count<152000)$fatal(1,"incomplete coverage");
    $display("PASS collector boundary");
    $finish;
 end
endmodule
"""


def measure(inputs, output):
    output.mkdir(parents=True, exist_ok=False)
    results = {}
    for name, filename in INPUTS.items():
        pins = inputs / filename
        cases = {}
        for lead in (SCRUB + 1, SCRUB):
            test = f"{name}-{lead}"
            script = bench(lead)
            (output / f"{test}.sv").write_text(script, encoding="utf-8")
            log = run(test, inputs / name, "replay1106", script, MODULES, OUT=output, pins=pins)
            edges = [list(map(int, row)) for row in SOURCE.findall(log)]
            captures = [list(map(int, row)) for row in CAPTURE.findall(log)]
            expected = int(lead > SCRUB)
            assert len(edges) == 2 and edges[1][1] - edges[0][1] == PERIOD, edges
            assert [row[2:] for row in edges] == [[1, 1, 0], [expected, expected, 0]], edges
            assert [row[0] for row in captures] == list(range(1, 2+expected)), captures
            assert all(row[2] for row in captures)
            latency = captures[0][1] - edges[0][1]
            if expected:
                assert captures[1][1] - edges[1][1] == latency
            cases[str(lead)] = dict(source_opportunities=len(edges), accepted=len(captures),
                                    first_capture_ready_cycles=latency,
                                    ready_to_release_cycles=PERIOD-lead-latency)
        results[name] = dict(pins_sha256=hashlib.sha256(pins.read_bytes()).hexdigest(), cases=cases)
    return dict(period_cycles=PERIOD, required_release_lead_cycles=SCRUB+1, scenes=results,
                scope="collector RTL with recorded visible pins and imposed NTSC blanking cadence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = measure(args.inputs.resolve(), args.out.resolve())
    data = json.dumps(result, indent=2) + "\n"
    (args.out / "result.json").write_text(data, encoding="utf-8")
    print(data)
