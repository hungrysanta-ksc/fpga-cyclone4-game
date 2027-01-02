# SPDX-License-Identifier: MIT
from arm_fps1478 import BASE,OUT
from prepare_boards1311 import edit
from shutil import copytree

def prepare(mode='observer'):
    assert mode in ('observer','trace')
    path=OUT/mode/'v47'
    copytree(BASE.parent/'nes-window1475/active/v47',path)
    # V47 debug only: reclaim the unused SPI73 stage-6 counter and
    # pre-boot vector history. Preserve stage, error and startup readiness.
    edit(path/'nes_screen_status151.sv',("flags,frames,8'd3","flags,16'd0,8'd3"),
         ("(stage==0 && error_code==0)?{1'b0,boot_order}:error_code","error_code"))
    if mode=='trace':
        edit(path/'nes_screen_status151.sv',('.show(wr_end && pa_prev==0)',".show(rd_sync[1] && !rd_previous && addr_sync==24'h006001)"))
        counters(path,mode)
        return
    # Keep SPI73 bit 6 (startup222 readiness), stage and error.
    # Drop the optional vector and asynchronous raw pin history.
    edit(path/'nes_screen_status151.sv',
         ("drive_sync[1],active_sync[1],!write_n,!romsel_n,!read_n,flags,16'd0",
          "drive_sync[1],active_sync[1],6'd0,16'd0"))
    # Count the three destination types from every DMA source bank.
    edit(path/'nes_screen_status151.sv',("!rd_previous && addr_sync[23:16]==8'h7f &&","!rd_previous &&"),
         ('reg addr_stable,' ,"reg was_probe;always @(posedge clk)was_probe<=addr_sync==24'h006001;\n reg addr_stable,"))
    edit(path/'nes_screen_status151.sv',('.show(wr_end && pa_prev==0)',".show(rd_sync[1] && !rd_previous && was_probe)"))
    # Decode the PA destination once, retaining both synchronization
    # stages but only one delayed match bit instead of a delayed byte.
    edit(path/'nes_screen_status151.sv',
         ('pa_meta,pa_sync,pa_prev;', 'pa_meta,pa_sync;reg to_ppu;'),
         ('pa_prev<=pa_sync;', "to_ppu<=pa_sync==8'h18 || pa_sync==8'h19 || pa_sync==8'h22 || pa_sync==8'h04;"),
         ("(pa_prev==8'h18 || pa_prev==8'h19 || pa_prev==8'h22 || pa_prev==8'h04)",'to_ppu'))
    counters(path,mode)

def counters(path,mode):
    edit(path/'nes_display1010.sv',(' reg [14:0] count;', ''' // 1478 debug only. Count A-bus-to-PPU byte strobes and the
 // receiver's $6001 STOP probes in the VBlank loop. Hold after
 // retirement until the next packet. No credit/ack/control feedback.
 reg [13:0] bytes_seen;
 reg [11:0] probes;
 reg live;
 reg [14:0] count;'''),("   reply<=8'd0;",'''   if(clear || retired)live<=0;
   else if(header)live<=1;
   if(clear || (header && !live))begin
     bytes_seen<=0;probes<=0;
   end else if(live)begin
     if(dma && !(&bytes_seen))bytes_seen<=bytes_seen+1'b1;
     if(show && !(&probes))probes<=probes+1'b1;
   end
   // SPI78 is read only after checked final E0, before the next BEGIN.
 end
 always @* begin
   case(index[1:0])
    1:reply=bytes_seen[7:0];
    2:reply={2'b10,bytes_seen[13:8]};
    3:reply=probes[7:0];
    0:reply={4'hd,probes[11:8]};
   endcase'''))

    if mode=='trace':
        p=path/'nes_display1010.sv'
        text=p.read_bytes().decode().replace('A-bus-to-PPU','WRAM-to-PPU').replace(' end\n always @* begin\n   case(index','   case(index').replace(':reply=',':reply<=')
        p.write_bytes(text.encode())

if __name__=='__main__':prepare()
