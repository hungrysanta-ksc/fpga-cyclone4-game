# SPDX-License-Identifier: MIT
"""Skip a disabled lookup's scrub and keep 512-byte CHR invalidation receipts."""
from prepare_fps1387 import TREE,OUT as LAST,NAME,REPO,edit,shutil,sys
BASE=LAST/'arm04'
RTL=LAST/'fit02'
OUT=LAST.parent/'nes-window1388'

def board(src):
    frame=src/'nes_native_frame201.sv'
    planes=src/'nes_native_planes165.sv'
    assert '.TILE_QUERY(0)' in (src/'nes_native_capture201.sv').read_text()
    edit(frame,('nes_native_planes165 fetch(', 'nes_native_planes165 #(.SCRUB_TILES(TILE_QUERY)) fetch('))
    edit(planes,('module nes_native_planes165(', 'module nes_native_planes165 #(parameter SCRUB_TILES=1)('),
         ('if(scrub==16383)initialized<=1;', '''// Only query kind 6 can observe this array. Keep one release
    // bubble and the complete scrub for every querying consumer.
    if(!SCRUB_TILES || scrub==16383)initialized<=1;'''))
    # Match the existing previous tag/data stage. Stop and fault are
    # still evaluated on the synchronized write-end edge.
    edit(src/'nes_sink_bus165.sv',
         (' reg [1:0] sample_valid;', """ reg [1:0] sample_valid;
 reg progress_match;"""),
         (' wire tr_read='," always @(posedge clk)progress_match<=address_sync==24'h00601d && data_sync==8'ha5;\n wire tr_read="),
         ('if(address_previous[3:0]==13&&!stop&&!fault)map_progress<=1;',''),
         ('if(active&&write_sync&&!write_previous&&read_previous)begin',
          """if(active&&write_sync&&!write_previous&&read_previous)begin
    if(progress_match && !stop && !fault)map_progress<=1;"""))
    live=src/'nes_live_joint.sv'
    if '// receipt1386 begin' not in live.read_text():return
    assert '.WIDTH(12)' in live.read_text()
    edit(live,('reg [3:0] dirty1373;', 'reg [7:0] dirty1373;'),
         ('dirty1373[changed_group[4:3]]','dirty1373[changed_group[4:2]]'),
         ("{1'b0,{2{~dirty1373}}}", "{1'b0,~dirty1373}"),
         ('.fine_receipt(fine_receipt),.clean_pages(clean_pages),.chr_unchanged(&clean_pages)',
          """// 2235: bit 3 clear = exact 128B group; set = clean 512B mask.
 .fine_receipt(1'b1),.clean_pages(clean_pages),.chr_unchanged(!fine_receipt)"""))

def prepare(root):
    for rel in (TREE,'shared/191','shared/sh2u'):
        shutil.copytree(RTL/rel,root/rel)
        board(root/rel)
if __name__=='__main__':prepare(OUT/sys.argv[1])
