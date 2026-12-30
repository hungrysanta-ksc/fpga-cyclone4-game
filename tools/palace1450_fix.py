# SPDX-License-Identifier: MIT
"""Retain a representative for one non-blank vertical pattern per capture."""
import shutil

def replace(dst,name,pairs):
    p=dst/(name+'.sv')
    s=p.read_text()
    for old,new in pairs:
        assert s.count(old)==1,old
        s=s.replace(old,new)
    p.write_text(s)

def apply(dst):
    replace(dst,'nes_checkpoint_memory',[
        ('stable, invalid, blank_bg,','stable, invalid, output wire [8:0] blank_bg,'),
        ('stable,invalid,blank_bg,','stable,invalid,output wire [8:0] blank_bg,'),
        ('output reg blank);','output reg [8:0] blank);'),
        ('reg flags[','reg [8:0] flags['),
        (' wire zero_byte=(value==0);',''' // {valid, mask} names exactly the 16-byte pattern mask x8, zero x8.
 // The all-zero mask retains the blank class. Invalid entries never match.
 reg [7:0] mask;
 wire byte_equal = offset[3] ? (value==0) : (value==mask);'''),
        ('prefix<=zero_byte && (offset[3:0]==0 || prefix);','''if(offset[3:0]==0)mask<=value;
     prefix<=offset[3:0]==0 || (prefix && byte_equal);'''),
        ('<=prefix && zero_byte;', '<={prefix && byte_equal,mask};'),
        ('input wire clk,clear,valid,blank,input', 'input wire clk,clear,valid,input wire [8:0] blank,input'),
        ('wire eligible=valid && blank && !fetch[49] && !fetch[56] && !fetch[61];',
         '''wire ordinary=valid && blank[8] && !fetch[49] && !fetch[56] && !fetch[61];
 wire eligible=ordinary && blank[7:0]==0;
 reg have_line;
 reg [7:0] line_mask;
 reg [13:0] line_rep;
 always @(posedge clk)
   if(clear)have_line<=0;
   else if(ordinary && blank[7:0]!=0 && !have_line)begin
     line_mask<=blank[7:0];
     line_rep<={fetch[63],fetch[12:0]};
     have_line<=1;
   end
 wire same_line=ordinary && have_line && line_mask==blank[7:0];'''),
        ('{representative[13],fetch[62:13],representative[12:0]} : fetch;',
         '''{representative[13],fetch[62:13],representative[12:0]} :
   same_line ? {line_rep[13],fetch[62:13],line_rep[12:0]} : fetch;''')])
    replace(dst,'nes_live_joint',[('wire chr_grant,chr_req,blank_bg;', 'wire chr_grant,chr_req; wire [8:0] blank_bg;')])
    for name in ('nes_native_capture201','nes_native_frame201'):
        replace(dst,name,[('input wire blank_bg,snapshot_conflict,','input wire [8:0] blank_bg,input wire snapshot_conflict,')])

if __name__=='__main__':
    from palace1450 import ROOT
    from prepare_fps1440 import ARM
    dst=ROOT/'fixed/cool'
    shutil.copytree(ARM/'cool',dst,dirs_exist_ok=True)
    apply(dst)
