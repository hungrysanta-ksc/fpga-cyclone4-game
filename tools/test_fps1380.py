# SPDX-License-Identifier: MIT
"""Read the actual 1379 compressed D1 payload through both CDC mailboxes and SPI."""
from arm_fps1380 import OUT,RTL,REPO,TREE,shutil,sys
from test_fps1372 import spi
import test_fps1370 as bench, capture_fps1380
from clock_fps1378 import source
from plan_cart1106 import fields
import json,re
from binascii import crc_hqx

def parts(key):
    if (OUT/'pins/wide1'/('replay-1117-'+key+'-vsim.log')).exists():
        return fields(key,OUT=OUT/'pins/wide1',edition=1117)
    return source(key)

def wire(root,keys):
    tb=(REPO/'tools/sender652_tb.sv').read_text()
    tasks=(REPO/'tests/nes-functional/native_spi165_tb.sv').read_text()
    tasks=tasks[tasks.index(' function automatic [7:0] c8'):tasks.index(' always @(posedge clk)if(!reset')]
    tb=tb.replace('// SPI_TASKS',tasks.replace('tx[','spi_tx[').replace('#190.476','#95.238'))
    tb=tb.replace('dut(clk,reset','dut(1\'b0,1\'b0,1\'b0,clk,reset')
    tb=tb.replace('.patch_count(patches)',".fine_receipt(1'b0),.chr_unchanged(1'b0),.clean_pages(8'd0),.patch_count(patches)")
    tb=tb.replace('file_in=$fopen("scenes.txt","r");out=$fopen("blocks.txt","w");','file_in=$fopen("pins.txt","r");')
    tb=tb.replace('   $readmemh($sformatf("scene%0d.hex",g),scene);','''   for(j=0;j<nb;j++)begin
     if($fscanf(file_in,"%d %h",r,scene_in)!=2)$fatal(1,"scene");
     scene[r]=scene_in;
   end''').replace('integer file_in','reg [63:0] scene_in;integer file_in')
    tb=tb.replace('for(i=0;i<nb;i++)','for(i=0;i<96;i++)')
    tb=tb.replace('$fwrite(out,','$write(').replace('"%0d %0d %0d %0d "',' "D1 %0d %0d %0d %0d "')
    tb=tb[:tb.index('    if(i==nb-2)')]+'''    if(length==12 && {rxsaved[1],rxsaved[2]}==16'he003)break;
    if(length==12 && {rxsaved[1],rxsaved[2]}==16'he001)begin request(8'hd3,g,1);transfer(8);status_check;end
   end
   if(i>=96 || fault || err)$fatal(1,"end");
   owned=0;repeat(12)@(negedge nes);
  end
  $display("PASS input1380");$finish;
 end
 initial begin #2000000000;$fatal(1,"timeout");end
endmodule
'''
    tb=tb.replace('reg [7:0] rx[0:258];','reg [7:0] rx[0:258],rxsaved[1:2];reg last_rec;').replace("    request(8'hd2","    last_rec=dut.terminal && !dut.transform && length>=12;rxsaved[1]=rx[length-11];rxsaved[2]=rx[length-10];request(8'hd2")
    tb=tb.replace('length==12 && {rxsaved','last_rec && {rxsaved')
    rows=[]
    for i,k in enumerate(keys,1):
        a=parts(k)
        assert len(a[1])==len(a[4])==224 and len(a[0])%33==len(a[7])%256==0
        rows.append(f'{i} {len(a[0])//33} {len(a[2])} {len(a[3])} {len(a[5])//32} {len(a[7])//256} {sum(map(len,a))}')
        for t,group in enumerate(a):
            rows.extend(f'{t*2048+j} {x:x}' for j,x in enumerate(group))
    pin=root/'geometry.hex'
    pin.write_text('\n'.join(rows)+'\n')
    log=spi.run('d1',RTL/TREE,'sender652_tb',tb,'nes_native_export203 nes_native_mailbox165 nes_geometry_sender653 nes_input_times1035 nes_native_spi165',OUT=root,pins=pin)
    groups={k:[] for k in keys}
    for g,i,t,c,raw in re.findall(r'D1 (\d+) (\d+) (\d+) (\d+) ([a-fA-F0-9]+)',log):
        b=bytes.fromhex(raw)
        assert crc_hqx(b[:-2],65535)==int.from_bytes(b[-2:],'big')
        q=groups[keys[int(g)-1]]
        assert len(q)==int(i)
        q.append([int(t),b[:-2].hex()])
    for k,q in groups.items():
        assert q[0][1][:4]=='e000' and q[-1][1][:4]=='e003'
        print(k,len(q),sum(len(x[1])//2 for x in q),flush=True)
    (root/'d1.json').write_text(json.dumps(groups,indent=2))

if __name__=='__main__':
    root=OUT/sys.argv[1]
    args=sys.argv[2:]
    if args[0]=='wire':wire(root,args[1:])
    else:
        if not (root/TREE).exists():shutil.copytree(RTL/TREE,root/TREE)
        bench.state=capture_fps1380.state
        for k in args:bench.sample(root,k,1)
