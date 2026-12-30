# SPDX-License-Identifier: MIT
"""Exercise all fitted ROM service variants with their real sleep gating expression."""
from pathlib import Path
import json
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from hashlib import sha256

from boards1458 import DATA, OUT, NAMES, MISSING, base

BIN=Path('C:/altera_standard/25.1std/questa_fse/win64')
WORK=OUT/'guard'
TB=r"""
module guard_@NAME@(input wire clk,reset,ready,state_sleep,resp,bad,
                    input wire [24:0] addr, input wire [21:0] response,
                    output wire request,valid,fault, output wire [3:0] code);
 wire rom_ready=ready;
 wire [21:0] pin;
 wire [7:0] data;
 rom_@NAME@ r(.clk(clk),.reset(reset),@CONFIG@
    .ppu_prefetch_valid(1'b0),.ppu_prefetch_address(22'd0),
    .cpu_address_valid(1'b1),.ppu_address_valid(1'b0),
    .cpumem_addr(addr),.cpumem_read(1'b1),.cpu_sample(1'b0),
    .ppumem_addr(22'd0),.ppumem_read(1'b0),.ppu_sample(1'b0),
    @GATE@,.rom_request(request),.rom_address(pin),
    .rom_response(resp),.rom_error(bad),.rom_response_address(response),.rom_data(8'hc5),
    .cpu_valid(valid),.cpu_data(data),.fault(fault),.error_code(code));
 always @(posedge clk) if(!reset)begin
    if(request && pin!==addr[21:0])$fatal(1,"@NAME@ address");
    if(valid && data!==8'hc5)$fatal(1,"@NAME@ data");
 end
endmodule
"""

SEQUENCE=r"""
module testguard;
 reg clk=0,reset=1,ready=1,sleep=1,resp=0,bad=0;
 reg [24:0] addr=25'h6;
 reg [21:0] response=22'd0;
 wire [@LAST@:0] req,ok,fault;
 wire [(@LAST@+1)*4-1:0] code;
 @INST@
 task automatic tick;
    begin #5;clk=1;#5;clk=0;end
 endtask
 initial begin
    tick();reset=0;
    for(integer i=0;i<256;i++)begin
       addr=i+1;#1;
       if(req!=='0 || fault!=='0)$fatal(1,"grant during restore %h",req);
       tick();
    end
    sleep=0;ready=0;#1;
    if(req!=='0)$fatal(1,"backend busy");
    tick();ready=1;#1;
    if(req!=='1)$fatal(1,"missing grant %h",req);
    tick();sleep=1;response=addr[21:0];resp=1;#1;
    if(req!=='0 || ok!=='1)$fatal(1,"pending response lost %h",ok);
    tick();resp=0;#1;
    if(ok!=='1 || fault!=='0)$fatal(1,"cache not filled");
    addr=25'h543;#1;
    if(req!=='0)$fatal(1,"second transient read");
    sleep=0;#1;
    if(req!=='1)$fatal(1,"resume");
    tick();sleep=1;response=addr[21:0];resp=1;bad=1;tick();
    if(fault!=='1 || code!== {(@LAST@+1){4'd5}})$fatal(1,"hidden error %h",fault);
    reset=1;resp=0;bad=0;tick();reset=0;sleep=0;tick();sleep=1;
    repeat(257)tick();
    if(fault!=='1)$fatal(1,"dropped timeout %h",fault);
    reset=1;tick();#1;
    if(req!=='0 || fault!=='0)$fatal(1,"reset");
    $display("PASS all @COUNT@ guard variants");
    $finish;
 end
endmodule
"""


def stage():
    WORK.mkdir(exist_ok=True)
    src=[]
    instances=[]
    hashes={}
    for i,n in enumerate(sorted(NAMES | {'chrram-debug'})):
        tree=DATA/n/'board'
        service=(tree/'nes_rom_service.sv').read_text()
        live=(tree/'nes_live_joint.sv').read_text()
        assert service.count('module nes_rom_early(')==1
        assert live.count('.sleeping(state_sleep)')==1
        gate,=re.findall(r'(\.rom_ready\(rom_ready && !state_sleep\)),\.rom_request\(rom_request\)',live)
        key=n.replace('-','_')
        head=service.split('module nes_rom_early(')[1].split(');')[0]
        config=[]
        for v in re.split(r',(?=\s*(?:input|output))',head):
            if 'input' in v:
                names=re.sub(r'input wire\s+(\[.*?\]\s+)?','',v).strip().split(',')
                if 'clk' in names:
                    break
                config.extend(names)
        assert all(z.isidentifier() for z in config)
        inst=''.join(f".{v}(1'b0)," for v in config)
        src.append(service.replace('module nes_rom_early(',f'module rom_{key}('))
        src.append(TB.replace('@NAME@',key).replace('@CONFIG@',inst).replace('@GATE@',gate))
        instances.append(f'guard_{key} u{i}(clk,reset,ready,sleep,resp,bad,addr,response,req[{i}],ok[{i}],fault[{i}],code[{4*i}+:4]);')
        hashes[n]=sha256((tree/'nes_rom_service.sv').read_bytes()).hexdigest()
    count=len(hashes)
    assert count==42
    src.append(SEQUENCE.replace('@INST@','\n'.join(instances)).replace('@LAST@',str(count-1)).replace('@COUNT@',str(count)))
    (WORK/'guard.sv').write_text('\n'.join(src))
    return hashes


def main():
    hashes=stage()
    if '--prepare' in sys.argv:
        return
    with TemporaryDirectory(prefix='guard1458-') as tmp:
        for tool,args in [('vlib',['work']),('vlog',['-sv',WORK/'guard.sv']),
                          ('vsim',['-c','testguard','-do','onerror {quit -code 1}; run -all; quit -f'])]:
            log=WORK/(tool+'.log')
            with log.open('wb') as f:
                subprocess.run([BIN/(tool+'.exe'),*args],stdout=f,stderr=subprocess.STDOUT,cwd=tmp,timeout=200,check=True)
            trace=log.read_text(errors='replace')
            assert '** Fatal' not in trace and '** Error' not in trace
        assert 'PASS all 42 guard variants' in trace
    result=dict(boards=len(NAMES),profiles=len(hashes),guard_added=sorted(MISSING),sleep_addresses=256,
                checked=['blocked','backpressure','resume','response_in_sleep','data','fault','timeout','reset'],
                source=hashes)
    (WORK/'summary.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
