# SPDX-License-Identifier: MIT
# Reuse the unchanged 1372 MXR with the earlier no-input snapshots.
import test_fps1370 as test
from capture_fps1373 import state, OUT
import sys
from prepare_fps1372 import OUT as PRIOR, TREE
import shutil
def checks(root=OUT/'fit01',pages_only=False):
    from prepare_fps1373 import pages,RTL
    from test_fps1372 import test as export,mixed_path,spi,boundary,CARTS
    for name in ('mxr','mxr192','191','sh2u'):
        src=root/TREE
        if name in ('191','sh2u'):
            src=root/'shared'/name
            if not src.exists():
                shutil.copytree(RTL/'candidates/debug'/name,src)
                pages(src)
        live=(src/'nes_live_joint.sv').read_text()
        logic=live.split('assign fine_receipt=0;')[1].split('assign clean_pages=')[0]
        logic+='assign clean_pages='+live.split('assign clean_pages=')[1].split(';')[0]+';'
        expected="ee" if 'WIDTH(12)' in live.split('nes_mixed_snapshot1067 #(')[1][:32] else "aa"
        def hook(tb):
            fixture="""
 wire [95:0] tx;
 wire [7:0] clean_pages;
 wire capture_begin611=start,snapshot_ready=can_start,chr_changed=changed;
 wire native_release_frame=release_in,native_geometry_valid=1;
 wire [3:0] native_export_error=0;
 wire [5:0] changed_group=0;
 integer captures;
 always @(posedge clk)if(reset)captures<=0;else if(start)captures<=captures+1;
 always @(negedge clk)if(!reset && tx_valid && export_dut.state==1)
   if(tx[11:4] !== (captures==1 ? 8'h00 : 8'hEXPECTED))$fatal(1,"page receipt %h",tx[11:4]);
 """.replace("EXPECTED",expected)
            return tb.replace(' wire [95:0] tx;', '').replace('q<=pattern^',"q<=(scan[11:10]==0?pattern:8'h31)^").replace(' nes_mixed_snapshot1067 #(',fixture+logic+'\n nes_mixed_snapshot1067 #(').replace('.clean_pages({8{clean}})', '.clean_pages(clean_pages)')
        for phase in (1,2):
            export(root,src,f'pages-{name}-{phase}',1,phase,name=='mxr192',hook)
    if pages_only:return
    for name in CARTS:mixed_path(root,name)
    boundary(root)
    shutil.copyfile(RTL/'kuro-gameplay.bin',root/'kuro-gameplay.bin')
    spi.checkpoint(OUT=root,CARTS={TREE:CARTS['mx195s']},cart_name=TREE,scene='kuro',words=2146)
    print('PASS guards',flush=True)

if __name__=='__main__':
    trial=OUT/sys.argv[1]
    if not (trial/TREE).exists():shutil.copytree(PRIOR/'trial01/fit/inputs',trial/TREE)
    test.state=state
    for key in sys.argv[2:]:
        if key=='pages':checks()
        elif ':' in key:
            import capture_fps1370 as far
            k,phase=key.split(':')
            test.state=far.state if int(k[1:])>1000 else state
            test.sample(trial,k,int(phase))
        else:test.sample(trial,key,1)
