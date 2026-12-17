# SPDX-License-Identifier: MIT
"""Keep an immutable E0 snapshot and the live ACK in one physical RAM."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from build_nes_verify1183 import QUARTUS, ROOT, replace


def stage_area(board):
    shutil.copyfile(ROOT / 'src/nes/rtl/nes_e0_store1194.sv', board / 'nes_e0_store1194.sv')
    replace(board / 'board.qsf', [('SYSTEMVERILOG_FILE nes_e0_image1184.sv',
                                   'SYSTEMVERILOG_FILE nes_e0_store1194.sv')])
    endpoint = board / 'nes_sink_spi165.sv'
    text = endpoint.read_text()
    old_snapshot = text[text.index(' nes_e0_image1184 image('):text.index('reg [7:0] reply,status_crc;')]
    replace(endpoint, [
        ('reg [95:0] ack_work;', '''reg [7:0] returned_op;
 reg [15:0] returned_generation;
 reg zero_status,one_status,signature_lo,signature_hi;
 wire [7:0] checked_ack;'''),
        (old_snapshot, ''' wire ack_store=!reset && ack_write && enable && !fault && packet_ready && ack_index<12 && !ack_publish;
 nes_e0_store1194 image(.clk(clk),.reset(reset),.load(!reset && byte_step && byte_count==0),
   .ack_valid(ack_valid),.first_write(ack_mask==0),.write_ack(ack_store),.write_index(ack_index),.write_byte(ack_byte),.check_index(check_index),
   .accepted(accepted),.retired(retired),.pos(byte_count[3:0]),
   .advance(byte_step),.value(frozen_byte),.check_byte(checked_ack));
 '''),
        ('ack_work[15:8],tr_gen=ack_work[79:64]', 'returned_op,tr_gen=returned_generation'),
        ('ack_work<=0;', '''returned_op<=0;returned_generation<=0;zero_status<=1;one_status<=0;
   signature_lo<=0;signature_hi<=0;'''),
        ('ack_work[ack_index*8+:8]<=ack_byte;', '''case(ack_index)
      0:begin zero_status<=ack_byte==0;one_status<=ack_byte==1;end
      1:returned_op<=ack_byte;
      8:returned_generation[7:0]<=ack_byte;
      9:returned_generation[15:8]<=ack_byte;
      10:signature_lo<=ack_byte==8'h65;
      11:signature_hi<=ack_byte==8'h9a;
      default:;
    endcase
    '''),
        ("ack_work[95:80]!=16'h9a65", "!(signature_lo && signature_hi)"),
        ("ack_work[15:8]!=read_data || ack_work[7:0]!=(read_data==3?8'd1:8'd0)",
         "returned_op!=read_data || !(read_data==3?one_status:zero_status)"),
        ('ack_work[check_index*8+:8]!=read_data', 'checked_ack!=read_data')
    ])
    # Same registered tag lookup on the NES clock. Plan delivery only exposes the
    # alternate tag after CHECK; CAPTURE writes cannot collide with a valid plan.
    replace(board / 'nes_plan_batch206.sv', [('ramstyle="logic"', 'ramstyle="M9K, no_rw_check"')])
    replace(board / 'nes_sink_bus165.sv', [(' reg [7:0] list_rom',
                                             ' (* romstyle="M9K" *) reg [7:0] list_rom')])


def build(source, out, mailbox=False):
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='board1194-') as directory:
        board = Path(directory) / 'board'
        shutil.copytree(source, board)
        stage_area(board)
        if mailbox:
            from stage_nes_mailbox1194 import stage_mailbox
            stage_mailbox(board)
        shutil.copytree(board, out / 'inputs')
        with (out / 'compile.log').open('wb') as log:
            rc = subprocess.run([QUARTUS / 'quartus_sh.exe', '--flow', 'compile', 'board'],
                                cwd=board, stdout=log, stderr=subprocess.STDOUT).returncode
        if (board / 'output_files').is_dir():
            shutil.copytree(board / 'output_files', out / 'output_files')
        return rc


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--mailbox', action='store_true')
    args = p.parse_args()
    raise SystemExit(build(args.source, args.out, args.mailbox))
