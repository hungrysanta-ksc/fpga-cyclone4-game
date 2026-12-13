# SPDX-License-Identifier: MIT
"""Share the collector's row M9K with the checked per-bank column directory."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from build_nes_verify1183 import QUARTUS, replace


def stage_rows(board):
    spool = board / 'nes_row_spool1189.sv'
    replace(spool, [
        ('first_col,output wire complete', 'first_col,input wire inspect_column,output wire column_ready,output wire complete'),
        ('reg [15:0] row[0:32];', 'reg [15:0] row[0:127];'),
        ('row[lane]<=cell_word;', 'row[{1\'b0,lane}]<=cell_word;'),
        ('reg [15:0] word_q,last_gen[0:1];', 'reg [15:0] last_gen[0:1];'),
        ('reg [5:0] rows_done[0:1],columns[0:63];', 'reg [5:0] rows_done[0:1];'),
        ('always @(posedge clk) word_q<=row[pos[6:1]];', '''// The host port writes the column only when the row's last SRAM write retires.
 // Row payload is confined to 0..32 on both clocks. The host owns 64..127.
 wire store_column=write_done && pos==65;
 wire [5:0] wanted_column={inspect_gen[0],inspect_group};
 reg [5:0] column_index,column_data;
 reg column_loaded,fetching_column,fetching_row,row_loaded;
 reg [15:0] ram_q,row_data;
 reg [5:0] requested_column;
 wire column_return=fetching_column && requested_column==wanted_column;
 wire replaced=store_column && {bank,held_group}==wanted_column;
 assign column_ready=!replaced && (column_return || (column_loaded && column_index==wanted_column));
 assign first_col=column_return ? ram_q[5:0] : column_data;
 wire read_row=!store_column && req_sync[1]!=ack && !row_loaded && !fetching_row;
 wire read_column=inspect_column && !store_column && !read_row && !column_ready;
 wire [6:0] host_addr=store_column?{1'b1,bank,held_group}:
                      read_column?{1'b1,wanted_column}:{1'b0,pos[6:1]};
 always @(posedge clk)begin
   if(store_column && !reset)row[host_addr]<={10'd0,held_col};
   ram_q<=row[host_addr];
 end
 always @(posedge clk or posedge reset)begin
   if(reset)begin fetching_row<=0;fetching_column<=0;row_loaded<=0;column_loaded<=0;end
   else begin
     fetching_column<=read_column;fetching_row<=read_row;
     if(read_column)requested_column<=wanted_column;
     if(fetching_column)begin
       column_loaded<=1;column_data<=ram_q[5:0];column_index<=requested_column;
     end
     // A same-address write must invalidate even an in-flight column return.
     if(store_column && ((column_loaded && column_index=={bank,held_group}) ||
        (fetching_column && requested_column=={bank,held_group})))column_loaded<=0;
     if(fetching_row)begin row_loaded<=1;row_data<=ram_q;end
     if(write_done && pos[0])row_loaded<=0;
   end
 end
 wire [15:0] word_q=fetching_row?ram_q:row_data;'''),
        ('assign write_req=req_sync[1]!=ack && !setup && !reset;',
         'assign write_req=req_sync[1]!=ack && (row_loaded || fetching_row) && !setup && !reset;'),
        ('assign collision=write_req &&', 'assign collision=req_sync[1]!=ack &&'),
        (' assign first_col=columns[{inspect_gen[0],inspect_group}];\n', ''),
        ('columns[{bank,held_group}]<=held_col;last_gen', 'last_gen'),
    ])
    replace(board / 'nes_row_cart1187.sv', [
        ('wire [5:0] col;', 'wire [5:0] col;wire column_ready;'),
        ('.first_col(col),', '.first_col(col),.inspect_column(state==SCAN),.column_ready(column_ready),'),
        ('.first_column(col),', '.first_column(col),.column_ready(column_ready),'),
    ])
    replace(board / 'nes_row_scan1188.sv', [
        ('input wire [5:0] groups,first_column,', 'input wire column_ready,input wire [5:0] groups,first_column,'),
        ('WORD:begin', 'WORD:if(column_ready || cells_closed || group_id>=group_count)begin'),
    ])


def stage_span_history(board):
    # Cursor order is group 0/page 0, group 0/page 1, ..., group 31/page 1.
    # An old span is read for the last time before advancing to the next span.
    replace(board / 'nes_row_scan1188.sv', [
        ('wire [5:0] span=index[10:5];', ''),
        ('reg [63:0] previous_mask,pending_mask;', '''reg [31:0] page0_history,page1_history;
 reg span_dirty,uncommitted;
 wire previously_dirty=col[5]?page1_history[0]:page0_history[0];'''),
        ('IDLE:if(start)begin', 'IDLE:if(start && !uncommitted)begin'),
        ('pending_mask<=0;', 'span_dirty<=0;'),
        ('previous_mask[span]?FRONTLO', 'previously_dirty?FRONTLO'),
        ('previous_mask[span] && !pending_mask[span]', 'previously_dirty && !span_dirty'),
        ('else if(expected_word!={data,front_lo})pending_mask[span]<=1;',
         'else if(expected_word!={data,front_lo})span_dirty<=1;'),
        ('if(visible && !previous_mask[span] && expected_word!={data,old_word[7:0]})pending_mask[span]<=1;',
         'if(visible && !previously_dirty && expected_word!={data,old_word[7:0]})span_dirty<=1;'),
        ('ADVANCE:if(&cursor)begin done<=1;state<=IDLE;end else begin cursor<=cursor+1\'b1;state<=WORD;end',
         '''ADVANCE:begin
         if(&col[4:0])span_dirty<=0;
         if(&cursor)begin done<=1;state<=IDLE;end
         else begin cursor<=cursor+1'b1;state<=WORD;end
       end'''),
        ('''if(reset || full_seed)previous_mask<=~64'd0;
   else if(commit_mask)previous_mask<=pending_mask;''', '''// Shift one completed span into the tail after its final use. No new frame
   // may see the speculative histories until the cart retires the checked ACK.
   // Partial scans and STOP must invalidate both histories, including unwritten tails.
   if(reset || full_seed || stop)begin
     page0_history<=~32'd0;page1_history<=~32'd0;uncommitted<=0;
   end else begin
     if(state==IDLE && start)uncommitted<=1;
     if(commit_mask)uncommitted<=0;
     if(state==ADVANCE && &col[4:0])begin
       if(col[5])page1_history<={span_dirty,page1_history[31:1]};
       else page0_history<={span_dirty,page0_history[31:1]};
     end
   end'''),
    ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--queue', action='store_true')
    parser.add_argument('--span-history', action='store_true')
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='board1193-') as temp:
        board = Path(temp) / 'board'
        shutil.copytree(args.source, board)
        stage_rows(board)
        if args.span_history:
            stage_span_history(board)
        if args.queue:
            from queue_nes1193 import apply_queue
            apply_queue(board)
        shutil.copytree(board, args.out / 'inputs')
        with (args.out / 'compile.log').open('wb') as log:
            rc = subprocess.run([QUARTUS / 'quartus_sh.exe', '--flow', 'compile', 'board'],
                                cwd=board, stdout=log, stderr=subprocess.STDOUT).returncode
        if (board / 'output_files').is_dir():
            shutil.copytree(board / 'output_files', args.out / 'output_files')
        return rc


if __name__ == '__main__':
    raise SystemExit(main())
