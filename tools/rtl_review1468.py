# SPDX-License-Identifier: MIT
from review_cart1468 import *
from loader_cart1102 import run
from pathlib import Path
import re

def bench():
    stage,main=Path('tools/line_review1468.sv').read_text().split('// SPLIT')
    paths=[]
    code=[]
    groups={}
    for k,b in sources().items():
        if k not in KEYS:continue
        files=[(root/f).read_text() for root in (b,OUT/k/'board') for f in (CAP,RASTER,'nes_patch_rows181.sv')]
        groups.setdefault(tuple(files),[]).append(k)
    for files,keys in groups.items():
        print(len(paths),keys,flush=True)
        for at in (0,3):
            i=len(paths)
            cap,raster,rows=files[at:at+3]
            def ports(src):
                header=src.split(');')[0]
                env=dict(backdrop="6'd15",bg1468="6'd15",bg_on="mask[3]",walk="5'd0",
                         small_bg="1'b0",vertical="1'b0",raw_full="1'b0",empty_obj="1'b0",
                         non_backdrop="non_backdrop",left_ink="left_ink",ink1468="ink1468")
                return ''.join('.%s(%s),'%(n,v) for n,v in env.items() if re.search(r'\b'+n+r'\b',header))
            rtl='\n'.join((cap,raster,rows))
            for module in ['nes_patch_rows181','nes_patch_capture181','nes_native_raster181']:
                rtl=rtl.replace(module,module+'_'+str(i))
            code.extend([rtl,stage.replace('@NAME@',str(i)).replace('@CAP@',ports(cap)).replace('@RASTER@',ports(raster))])
            paths.append(f'path_{i} p{i}(clk,reset,ce,start,done,drop,fault,query,force_raw,scanline,dot,color,idx,mask,data[{i}],hit[{i}],valid[{i}],errors[{i}],raw_valid[{i}],raw_errors[{i}]);')
    code.append(main.replace('@N@',str(len(paths))).replace('@PATHS@','\n'.join(paths)))
    return '\n'.join(code),list(groups.values())

if __name__=='__main__':
    sv,groups=bench()
    log=run('pairs',OUT,'review1468',sv,'',OUT=OUT,timeout=360)
    assert f'# PASS {len(groups)} variants' in log
    (OUT/'pairs.json').write_text(json.dumps(groups))
    print('PASS',len(groups),flush=True)
