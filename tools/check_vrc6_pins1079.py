"""Apply the exact same recorded PPU inputs to both versions of the collector."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from check_ff3_checkpoint_rtl import BIN
from prepare_vrc61079 import OUT, PRIOR
from probe_vrc61078 import ROOT
from replay_vrc6_slot1079 import PINS


def run(src, label):
    destination=OUT/label
    destination.mkdir(exist_ok=True)
    modules=('nes_native_compact181','nes_native_planes165','nes_native_raster181',
             'nes_patch_capture181','nes_patch_rows181','nes_native_frame201')
    names=','.join(name for name,width in PINS)
    inputs='\n'.join(f'wire [{width-1}:0] {name};' for name,width in PINS)
    width=sum(n for _,n in PINS)
    ports=','.join(f'.{n}({n})' for n,_ in PINS)
    original=(ROOT/'tests/nes-functional/ff3_checkpoint_tb.sv').read_text()
    dump=original[original.index('    $display("GEOMETRY '):].split('   end')[0].replace('proof_frame','field')
    tb=f"""module replay;
reg clk=0,reset=1;
always #5 clk=!clk;
reg [{width-1}:0] pins=0,record;
{inputs}
assign {{{names}}}=pins;
wire owned,valid,initialized;
wire [24:0] errors;
nes_native_frame201 #(.TILE_QUERY(0)) collector(.clk(clk),.reset(reset),.release_frame(owned),
 .rom_fault(1'b0),.query(1'b0),.query_kind(3'd0),.query_index(14'd0),.query_generation(16'd0),
 .initialized(initialized),.owned(owned),.geometry_valid(valid),.errors(errors),{ports});
reg settled=0;
reg [7:0] pixels[0:57343];
integer field=55,descriptor,at,last_tick=0;
always @(posedge clk)begin
 settled<=ppu_ce;
 if(settled && scanline>=8 && scanline<232 && dot>=2 && dot<=257)
  pixels[(scanline-8)*256+dot-2]<=color;
 if(owned)begin
  field++;
  $display("FIELD %0d %b %h %h %0d %0d",field,valid,errors,collector.patch_errors,collector.group_count,collector.patch_count);
  $write("SOURCE %0d ",field);for(int x=0;x<57344;x++)$write("%02h",pixels[x]);$display("");
  if(valid)begin
   {dump}
  end
 end
end
initial begin
 repeat(4)@(negedge clk);reset=0;wait(initialized);@(negedge clk);
 descriptor=$fopen("pins.txt","r");
 while($fscanf(descriptor,"%d %h",at,record)==2)begin
  if(at<last_tick)$fatal(1,"pin clock moved backwards");
  repeat(at-last_tick)@(negedge clk);
  pins=record;last_tick=at;
 end
 pins=0;repeat(80)@(negedge clk);
 if(field<59)$fatal(1,"missing capture %d",field);
 $display("PASS recorded PPU pins");$finish;
end
endmodule"""
    with tempfile.TemporaryDirectory(prefix='vrc6-pins-') as folder:
        work=Path(folder)
        (work/'tb.sv').write_text(tb)
        shutil.copyfile(OUT/'source-pins/pins.txt',work/'pins.txt')
        def call(name,*args):
            log=destination/(name+'.log')
            with log.open('wb') as f:
                p=subprocess.run([BIN/(name+'.exe'),*args],cwd=work,stdout=f,stderr=subprocess.STDOUT,timeout=600)
            text=log.read_text(errors='replace')
            if p.returncode or re.search(r'\*\* (?:Fatal|Error)',text):raise RuntimeError(text[-1200:])
            return text
        call('vlib','work')
        call('vlog','-sv',*[src/(m+'.sv') for m in modules],'tb.sv')
        log=call('vsim','-c','replay','-do','onerror {quit -code 1}; run -all; quit -f')
        assert 'PASS recorded PPU pins' in log


if __name__=='__main__':
    run(PRIOR/'board','pins-control')
    run(OUT/'board','pins-split')
