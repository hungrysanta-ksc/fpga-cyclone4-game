# SPDX-License-Identifier: MIT
"""Compare the old and new serial DAC front ends under the same synthetic tones."""
from prepare_cart1446 import OUT,PREV
from loader_cart1102 import run
import json,re

def check(k):
    if k=='lag':
        from test_lag1446 import check
        return check()
    root=OUT/k
    if k=='gim':
        from check_gim1445 import tb,extra
        tb=tb.replace('$display("PASS 32 PRG',extra+'  $display("PASS 32 PRG')
        step='m2();'
        files='cart_nrom nes_dac162'
        name='tones'
    else:
        from test_jbr1445 import TB as tb
        step='cpu();'
        files='cart_nrom nes_exrom_voyage1073 nes_dac162'
        name='pulse'
    mark='if(path.dac_sample>high)high=path.dac_sample;'
    assert tb.count(mark)==1
    tb=tb.replace(mark,mark+"""
    if(old.dac_sample>was_high)was_high=old.dac_sample;
    if(old.dac_sample<was_low)was_low=old.dac_sample;
    if(lost_old)$fatal(1,"old overrun");""")
    tb=tb.replace('module checks;',"""module checks;
 int was_high=-32768,was_low=32767;wire lost_old;""")
    tb=tb.replace(' nes_dac162 path(',''' old_dac old(.nes_clk(clk),.dac_clk(serial),.reset(reset),.inverted_sample(mixed),.overrun(lost_old));
 nes_dac162 path(''')
    tb=tb.replace('$finish;',"""$display("RANGE %0d %0d",was_high-was_low,high-low);
 if(high-low<((was_high-was_low)*19/10))$fatal(1,"level");
 $finish;""")
    ref=(PREV[k]/'nes_dac162.sv').read_text().replace('module nes_dac162(', 'module old_dac(')
    log=run(name,root/k,'checks',ref+'\n'+tb,files,OUT=root)
    print(log[-460:],flush=True)
    a,b=map(int,re.search(r'# RANGE (\d+) (\d+)',log).groups())
    assert a and b>0
    (root/'gain.json').write_text(json.dumps({'1445':a,'1446':b}))
