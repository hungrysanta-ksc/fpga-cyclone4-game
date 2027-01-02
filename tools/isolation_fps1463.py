# SPDX-License-Identifier: MIT
"""Cross-check independent slower listeners on the same pins, including PAL phase drift."""
from spi_fps1463 import OUT,boards
from loader_cart1102 import run
from hashlib import sha256
import json,re

def qualify():
    sources={}
    extras=[]
    instances=[]
    signatures={}
    for key,b in boards().items():
        for name,mod,inputs,sel in (
            ('nes_checkpoint_spi','nes_checkpoint_spi','.clk(nes),.ss(ss),.sck(sck),.mosi(mosi)','selected'),
            ('nes_rom_spi','nes_rom_spi_check','.mem_clk(mem),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi)','spi_selected'),
            ('nes_run_observer134','nes_run_observer134','.clk(nes),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi)','selected'),
            ('nes_screen_status151','nes_screen_status151','.clk(host),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi)','selected')):
            f=b/(name+'.sv')
            h=sha256(f.read_bytes()).hexdigest()
            signatures.setdefault(key,{})[name]=h
            if mod=='nes_screen_status151':
                deps=('nes_menu_reply','nes_display1010')
                for dep in deps:
                    signatures[key][dep]=sha256((b/(dep+'.sv')).read_bytes()).hexdigest()
                h=(h,*(signatures[key][dep] for dep in deps))
            if h in sources:continue
            text=f.read_text()
            if mod=='nes_rom_spi_check':
                # Some early sources reference shift before its declaration.
                m=re.search(r' reg \[7:0\] shift,command,[^;\n]*;',text)
                if m and text.index('always @')<m.start():
                    text=text.replace(m[0],'').replace('always @',m[0]+'\n always @',1)
            i=len(sources)
            if mod=='nes_screen_status151':
                for dep in deps:
                    body=(b/(dep+'.sv')).read_text()
                    special=f'{dep}_{i}'
                    extras.append(body.replace('module '+dep,'module '+special,1))
                    text=text.replace(dep+' ',special+' ')
            sources[h]=text.replace('module '+mod,'module unit'+str(i),1)
            instances.append(f'unit{i} d{i}(.reset(reset),{inputs},.{sel}(sel[{i}]));')
    top="""`timescale 1ps/1ps
module isolation;
 bit nes,host,mem,reset=1,ss=1,sck,mosi;
 integer nh=23281;
 always #(nh) nes=!nes;
 always #5952 host=!host;
 always #2976 mem=!mem;
 wire [@N@:0] sel;
 @INST@
 always @(sel or negedge ss)if(!reset && !ss && sel!=='0)$fatal(1,"shared select %h",sel);
 task automatic send(input byte op,input integer skew);
  @(negedge nes);#(skew);ss=0;#2000000;
  for(integer j=0;j<9;j++)begin
   for(integer i=7;i>=0;i--)begin
    mosi=op[i];#95238;sck=1;#95238;sck=0;
   end
   op=8'h59;
  end
  #2000000;ss=1;#2000000;
 endtask
 initial begin
  for(integer n=0;n<2;n++)begin
   nh=n==0?23281:23495;
   reset=1;#4000000;reset=0;#1000000;
   for(integer p=0;p<16;p++)begin
    @SEND@
   end
   $display("PASS isolation half=%0d",nh);
  end
  $finish;
 end
endmodule
""".replace('@N@',str(len(instances)-1)).replace('@INST@','\n'.join(instances)).replace(
        '@SEND@','\n'.join(f"send(8'h{op},1+p*2900);" for op in 'd0 d1 d2 d3 e0 e1 e8 e9 ea'.split()))
    log=run('isolation',OUT,'isolation',top+'\n'+'\n'.join(extras+list(sources.values())),'',OUT=OUT,timeout=360)
    assert log.count('# PASS isolation')==2
    data=dict(files=signatures,unique=len(instances),phases=16,commands=9,half_ps=[23281,23495])
    (OUT/'isolation.json').write_text(json.dumps(data))
    print('PASS',len(instances),'shared listeners')
if __name__=='__main__':qualify()
