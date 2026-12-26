# SPDX-License-Identifier: MIT
"""Test exact snapshot gate, write receipts and D2 stamps from the board sources."""
from prepare_fps1388 import OUT,REPO,TREE
from test_fps1372 import spi
import json,sys,runpy
from unittest.mock import patch

def check(root,case):
    src=root/TREE
    if case in ('wire','mixed'):
        import test_fps1380 as bus
        import feedback_fps1384 as archive
        run=spi.run
        def active(name,board,top,tb,*a,**kw):
            tb=tb.replace("dut(1'b0,1'b0,1'b0,clk","dut(2'd0,1'b0,1'b0,1'b0,clk")
            tb=tb.replace(".fine_receipt(1'b0),.chr_unchanged(1'b0),.clean_pages(8'd0)",
                ".fine_receipt(generation==3),.chr_unchanged(generation==2),.clean_pages(generation==3 ? 8'd20 : generation==2 ? 8'd255 : 8'd0)")
            if case=='mixed':
                tb=tb.replace(".fine_receipt(generation==3),.chr_unchanged(generation==2),.clean_pages(generation==3 ? 8'd20 : generation==2 ? 8'd255 : 8'd0)",
                              ".fine_receipt(1'b1),.chr_unchanged(1'b1),.clean_pages(generation==3 ? 8'd235 : generation==2 ? 8'd255 : 8'd0)")
            return run(name,board,top,tb,*a,**kw)
        keys=['u2867','u2870','u2873']
        if case=='mixed':
            base=root
            root=root/'mixed'
            root.mkdir(exist_ok=True)
        with patch.object(spi,'run',active),patch.object(bus,'RTL',base if case=='mixed' else root),patch.object(bus,'parts',archive.pin.parts):
            bus.wire(root,keys)
        stream=json.loads((root/'d1.json').read_bytes())
        seq,_,_=archive.inputs(2873)
        for i,key in enumerate(keys):
            actual=[bytes.fromhex(raw) for _,raw in stream[key]]
            expected=list(seq[i])
            if case=='mixed':
                h=bytearray(expected[0])
                v=int.from_bytes(h[4:12],'big')
                h[4:12]=((v&~4088)|(1<<48)|8|([0,255,235][i]<<4)).to_bytes(8,'big')
                expected[0]=bytes(h)
            elif i==2:
                h=bytearray(expected[0])
                v=int.from_bytes(h[4:12],'big')
                h[4:12]=((v&~4088)|(1<<48)|(20<<4)).to_bytes(8,'big')
                expected[0]=bytes(h)
            assert actual==expected,(i,actual[0][:12],expected[0][:12])
        print('PASS '+case,flush=True)
        return
    if case=='dots':
        import prepare_fps1377 as old
        run=spi.run
        def active(name,src,top,tb,*a,**kw):
            i=tb.index('   edge_check(2);tick();cycle=258;live_gen++;active=1;')
            j=tb.index('   fresh();retire=1;edge_check(2);',i)
            tb=tb[:i]+"""   edge_check(0);cycle=258;sample(0,1);sample('hffff,0);
   cycle=257;retire_gen=0;retire=1;edge_check(0);retire_gen=display_gen;retire=0;
"""+tb[j:]
            tb=tb.replace('fresh();edge_check(2);','fresh();retire=1;edge_check(2);').replace('clean 0->1','held clean blocked until END')
            return run(name,src,top,tb,*a,**kw)
        with patch.object(spi,'run',active),patch.object(old,'OUT',OUT),patch.object(sys,'argv',['test_fps1377.py',root.name,case]):
            runpy.run_module('test_fps1377',run_name='__main__')
        return
    if case=='timing':
        tb=(REPO/'tools/timing_fps1386.sv').read_text()
        spi.run(case,src,'timing1386',tb,'nes_input_times1035',OUT=root)
    elif case=='groups':
        writes=json.loads((OUT.parent/'nes-window1385/capture/writes.json').read_bytes())
        commands=[]
        for frame in (1466,2782,2876,2871):
            groups=[a>>7 for f,a,*_ in writes if f==frame]
            assert len(groups)==32 and len(set(groups))==1
            commands.extend(f'put({g});' for g in groups)
            commands.append(f'snap({256+groups[0]});')
        for folder,bit,label in [(src,0,case),(root/'shared/sh2u',32,'groups-sh2u')]:
            logic=(folder/'nes_live_joint.sv').read_text().split('// receipt1386 begin')[1].split('// receipt1386 end')[0]
            tb="""module groups1386;
 bit clk,reset,capture_begin611,snapshot_ready=1,chr_changed,native_release_frame,native_geometry_valid=1;
 bit [3:0] native_export_error;
 bit [5:0] changed_group;
 wire fine_receipt; wire [7:0] clean_pages;
 always #1 clk=!clk;
 """+logic+"""
 task automatic tick; @(negedge clk);endtask
 task automatic put(input int g);chr_changed=1;changed_group=g;tick();chr_changed=0;endtask
 task automatic snap(input int exp);
   capture_begin611=1;tick();capture_begin611=0;
   if({fine_receipt,clean_pages}!==exp)$fatal(1,"group %x expected %x",receipt1386,exp);
 endtask
 initial begin
   reset=1;tick();reset=0;snap(0);snap(255);
   for(int i=0;i<64;i++)begin put(i);put(i);snap(256+HIGH+(i&31));end
   for(int i=0;i<32;i++)for(int j=0;j<32;j++)if(i!=j)begin
     put(i);put(j);snap(255 ^ ((1<<(i>>2))|(1<<(j>>2))));
   end
   put(0);put(1);snap(254);put(9);put(27);snap(187);
   put(5);native_geometry_valid=0;native_release_frame=1;tick();
   native_geometry_valid=1;native_release_frame=0;put(3);snap(0);
   put(7);native_export_error=1;native_release_frame=1;tick();
   native_export_error=0;native_release_frame=0;snap(0);
   COMMANDS
   $display("PASS groups1386");$finish;
 end
endmodule""".replace('HIGH',str(bit)).replace('COMMANDS','' if bit else ''.join(commands))
            spi.run(label,folder,'groups1386',tb,'nes_chr_snapshot',OUT=root)
    else:raise ValueError(case)
    print('PASS',case,flush=True)
