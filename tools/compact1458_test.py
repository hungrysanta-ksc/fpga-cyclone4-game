# SPDX-License-Identifier: MIT
"""Pin miter for staged 1458 checkpoint SPI edits. Run first with --prepare to
generate the FLOAT wrapper job in the private compact-test directory. Invoke
that job using the project FLOAT launcher, never an inherited license file.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from compact1458 import apply
from prepare_boards1311 import REPO

OUT = REPO.parent/'probes/nes-window1458/compact-test'
BIN = Path('C:/altera_standard/25.1std/questa_fse/win64')
RTL = 'nes_checkpoint_spi.sv'


def selectors():
    # At a given count, bit, pending/reading/masked state the selector is
    # either a constant or a projection of one input bit. Zero + one-hot is
    # therefore exhaustive on its data inputs, not on the entire SPI FSM.
    n = 0
    for count in range(1, 13):
        for bit in range(8):
            for control in range(8):
                pending, reading, masked = [bool(control & mask) for mask in (1, 2, 4)]
                for i in range(105):
                    data = (1 << i) >> 1
                    word = data & ((1 << 64)-1)
                    address = (data >> 64) & 65535
                    flags = ((data >> 80) & 251) | (4 if pending else 0)
                    crc = (data >> 88) & 255
                    battery = (data >> 96) & 255
                    lane = (count & 7) ^ 4
                    mask = masked and lane < 4
                    chunk = 0 if reading or mask else (word >> (lane*8)) & 255
                    old = (flags if count == 1 else address >> 8 if count == 2 else
                           address & 255 if count == 3 else crc if count == 12 else
                           chunk if pending else battery if count == 4 else 0)
                    pos = (~bit) & 7
                    payload = not reading and not mask and (word >> ((lane << 3) | pos)) & 1
                    new = ((flags >> pos) & 1 if count == 1 else
                           (address >> ((((~count) & 1) << 3) | pos)) & 1 if count >> 1 == 1 else
                           (crc >> pos) & 1 if count == 12 else
                           payload if pending else count == 4 and (battery >> pos) & 1)
                    assert (old >> (7-bit)) & 1 == new
                    n += 1
    for old in range(256):
        for mosi in range(256):
            echo = True
            for bit in range(7, -1, -1):
                if ((old >> bit) & 1) != ((mosi >> bit) & 1):
                    echo = False
            assert echo == (mosi == old)
    return {'selector_cases': n, 'echo_byte_pairs': 65536}


MIDDLE = r"""
 wire selected_new,miso_new,hold_core_new,boot_hold_new,save_new,load_new,stream_done_new,bat_read_new,bat_write_new;
 wire [63:0] stream_read_new;wire [WIDTH-1:0] bat_addr_new;wire [7:0] bat_data_new;
 prior1458 #(.BOOT_HOLD(1)) ref_dut(.*);
 compact1458 #(.BOOT_HOLD(1)) edited(.selected(selected_new),.miso(miso_new),
   .hold_core(hold_core_new),.boot_hold(boot_hold_new),.save(save_new),.load(load_new),
   .stream_done(stream_done_new),.bat_read(bat_read_new),.bat_write(bat_write_new),
   .stream_read(stream_read_new),.bat_addr(bat_addr_new),.bat_data(bat_data_new),.*);
 int clocks=0;
 always @(negedge clk) begin
   clocks++;
   if({selected,miso,hold_core,boot_hold,save,load,stream_done,bat_read,bat_write,stream_read,bat_addr,bat_data} !==
      {selected_new,miso_new,hold_core_new,boot_hold_new,save_new,load_new,stream_done_new,bat_read_new,bat_write_new,
       stream_read_new,bat_addr_new,bat_data_new})$fatal(1,"pin mismatch at %t",$time);
 end
 wire bus_reply=miso;
"""

SCENARIO = r"""
 task automatic cold;
  reset=1;repeat(5)@(negedge clk);reset=0;ss=1;sck=0;
  paused=0;sleeping=0;restored=0;drained=1;stream_be=255;
  repeat(4)@(negedge clk);
  if(!hold_core || !boot_hold)$fatal(1,"STOP");
 endtask
 task automatic leave_sleep;
  repeat(3)@(negedge clk);sleeping=0;repeat(4)@(negedge clk);
  packet(0,0,0);if(rx[1][7] || !rx[1][5])$fatal(1,"finish");
 endtask
 initial begin
  logic [63:0] wanted;
  int total=0;
  cold();
  packet(8,BAT_LAST,8'ha5);if(writes!=1 || bat_data!==8'ha5 || bat_addr!==BAT_LAST)$fatal(1,"battery write");
  packet(7,BAT_LAST,0);packet(0,0,0);
  if({rx[2],rx[3]}!==BAT_LAST || rx[4]!==8'ha8)$fatal(1,"battery reply");
  packet(8,BAT_LAST+1,0);if(writes!=1)$fatal(1,"battery bound");
  packet(1,0,0,12);packet(1,0,0,14);packet(1,0,0,13,1);
  if(!boot_hold)$fatal(1,"bad PAUSE");
  packet(1,0,0);packet(3,0,0);if(saves)$fatal(1,"unsafe");
  paused=1;drained=0;packet(3,0,0);if(saves)$fatal(1,"undrained");
  drained=1;packet(3,0,0);if(saves!=1)$fatal(1,"SAVE");
  sleeping=1;
  for(int pass=0;pass<3;pass++)begin
   int idx;
   idx=pass==0?0:(pass==1?1:LAST);
   wanted=64'h05acc1f0fe5a8317 ^ {32'd0,idx};
   stream_be=(pass==0)?8'hf0:8'hff;
   issue(0,idx,wanted);
   if(pass==0)wanted[31:0]=0;
   packet(0,0,0);
   if(!rx[1][2] || {rx[2],rx[3]}!==idx)$fatal(1,"index");
   for(int j=0;j<8;j++)if(rx[4+j]!==wanted[j*8+:8])$fatal(1,"capture reply");
   // Recompute the CRC each time. A payload error alone must block the ACK.
   for(int i=0;i<64;i++)begin
    packet(5,idx,wanted^(64'd1<<i));
    if(acks!=total)$fatal(1,"echo accepted bit %0d",i);
   end
   packet(5,idx,wanted,13,1);packet(5,idx,wanted,10);packet(5,idx,wanted,14);
   packet(5,idx+1,wanted);packet(6,idx,wanted);
   if(acks!=total)$fatal(1,"bad ACK");
   packet(5,idx,wanted);total++;
   if(acks!=total)$fatal(1,"matching ACK");
  end
  leave_sleep();
  packet(4,0,0);if(loads!=1)$fatal(1,"RESTORE");
  sleeping=1;stream_be=255;
  for(int k=0;k<3;k++)begin
   int idx;
   idx=(k==2)?LAST:k;
   wanted=64'h0164fdf0a7bf9c0b ^ {32'd0,idx};
   issue(1,idx,~wanted);
   packet(0,0,0);
   for(int i=0;i<8;i++)if(rx[i+4]!==0)$fatal(1,"restore mask");
   packet(6,idx,wanted,13,1);packet(6,idx,wanted,11);packet(6,idx,wanted,14);
   packet(6,idx+1,wanted);packet(5,idx,wanted);if(acks!=total)$fatal(1,"bad DATA");
   packet(6,idx,wanted);total++;
   if(acks!=total || last_load!==wanted)$fatal(1,"matching DATA");
  end
  restored=1;@(negedge clk);@(negedge clk);restored=0;
  leave_sleep();
  packet(2,0,0);if(hold_core)$fatal(1,"resume");
  // Poisoned CPU mode, then STOP while a word is still pending.
  packet(1,0,0);packet(4,0,0);sleeping=1;issue(1,1,0);
  packet(6,1,64'h0003000000000000);packet(0,0,0);
  if(!rx[1][7] || acks!=total)$fatal(1,"CPU mode guard");
  cold();packet(1,0,0);paused=1;packet(3,0,0);sleeping=1;
  issue(0,1,64'hff);packet(5,1,64'hff,9);
  cold();packet(0,0,0);
  if(rx[1]!==3 || acks!=total)$fatal(1,"STOP leaked");
  $display("PASS pins clocks=%0d echo=192 accepted=%0d",clocks,acks);
  $finish;
 end
endmodule
"""


def stage(board):
    d = OUT/board
    d.mkdir(parents=True, exist_ok=True)
    source = OUT.parent/'images'/board/'board'/RTL
    shutil.copyfile(source, d/RTL)
    apply(d)
    old = source.read_text()
    width = int(re.search(r'output reg \[(\d+):0\] bat_addr', old)[1])+1
    count = int(re.search(r'WORDS=(\d+)', old)[1])
    assert f'index<{1<<width})' in old
    for path, module in [(source,'prior1458'), (d/RTL,'compact1458')]:
        text = path.read_text().replace('module nes_checkpoint_spi ',f'module {module} ')
        (d/f'{module}.sv').write_text(text)
    public = (REPO/'tests/nes-functional/ff3_spi_tb.sv').read_text()
    top = public[:public.index(' wire link_sleep')]
    top = top.replace('always #5 clk', 'always #23.280 clk').replace('[12:0] bat_addr', f'[{width-1}:0] bat_addr')
    code = public[public.index(' integer saves=0'):public.index(' initial if(LINK)')]
    code = code.replace('ss=0;#100;', 'ss=0;#2000;').replace('#60;sck=1;#45;', '#190.476;sck=1;#0.001;')
    code = code.replace('#15;sck=0;', '#190.475;sck=0;').replace('#65;ss=1;#100;', '#2000;ss=1;#4000;')
    tb = top + MIDDLE.replace('WIDTH',str(width)) + code + SCENARIO.replace('BAT_LAST', str((1<<width)-1)).replace('LAST', str(count-1))
    if 'output wire state_push' in old:
        # The serial walker shifts each registered byte into the word
        # before the CRC commits it. Compare both producer pins first.
        tb = tb.replace(' prior1458 #',""" wire state_push,state_push_new;
 wire [7:0] state_byte,state_byte_new;
 always @(posedge clk)begin
   if({state_push,state_byte}!=={state_push_new,state_byte_new})$fatal(1,"serial pin mismatch");
   if(state_push)stream_write<={state_byte,stream_write[63:8]};
 end
 prior1458 #""")
        tb = tb.replace('edited(.selected', 'edited(.state_push(state_push_new),.state_byte(state_byte_new),.selected')
    (d/'tb.sv').write_text(tb)
    return d


def run(d):
    with tempfile.TemporaryDirectory(prefix='cp1458-') as tmp:
        for file in ('prior1458.sv','compact1458.sv','tb.sv'):
            shutil.copyfile(d/file, Path(tmp)/file)
        for args in [('vlib','work'), ('vlog','-sv','prior1458.sv','compact1458.sv','tb.sv'),
                     ('vsim','-c','ff3_spi_tb','-do','onerror {quit -code 1}; run -all; quit -f')]:
            log = d/(args[0]+'.log')
            with log.open('wb') as handle:
                subprocess.run([BIN/(args[0]+'.exe'),*args[1:]],cwd=tmp,stdout=handle,stderr=subprocess.STDOUT,check=True,timeout=120)
            text = log.read_text(errors='replace')
            assert '** Fatal' not in text and '** Error' not in text, text[-600:]
    match = re.search(r'# PASS pins clocks=(\d+) echo=192 accepted=6', text)
    assert match and 'Errors: 0' in text
    staged = (d/RTL).read_bytes()
    source = OUT.parent/'images'/d.name
    if (source/'compact'/RTL).exists():
        assert (source/'compact'/RTL).read_bytes() == staged
    return dict(checked_clocks=int(match[1]), bad_payloads_rejected=192, acknowledged=6,
                prior_sha256=hashlib.sha256((source/'board'/RTL).read_bytes()).hexdigest(),
                sha256=hashlib.sha256(staged).hexdigest())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--prepare',action='store_true')
    parser.add_argument('boards',nargs='*',default=['fk','m5u'])
    args = parser.parse_args()
    assert all(re.fullmatch(r'[a-z0-9-]+', board) for board in args.boards)
    result = selectors()
    print(result, flush=True)
    stages = [stage(board) for board in args.boards]
    if args.prepare:
        job = OUT/'check.ps1'
        job.write_text("""$ErrorActionPreference='Stop'
& "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -Bu -X utf8 "$PSScriptRoot/../../../repository-nes-milestone/tools/compact1458_test.py" """ +
                       ' '.join(args.boards) + """ *> "$PSScriptRoot/check.log"
if ($LASTEXITCODE) {throw 'checkpoint miter failed'}
""")
        print(job)
    else:
        result['boards'] = {d.name:run(d) for d in stages}
        (OUT/'checked.json').write_text(json.dumps(result, indent=2)+'\n')
        print('PASS', result)


if __name__ == '__main__':
    main()
