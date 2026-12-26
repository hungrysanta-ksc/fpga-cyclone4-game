# SPDX-License-Identifier: MIT
from prepare_fps1372 import *
from test_boards1348 import mixed_path,spi,boundary,CARTS
from test_fps1370 import sample
import re
def test(root,folder,name,early,phase,alias=False,hook=None):
    live=(folder/'nes_live_joint.sv').read_text()
    expr,=re.findall(r'\.retire\((\w+ && retire_permitted204)\)',live)
    tb=(REPO/'tools/snapshot_fps1372.sv').read_text().replace('EARLY',str(early)).replace('PHASE',str(phase)).replace('RELEASE_EXPR',expr)
    width,base=re.search(r"nes_mixed_snapshot1067 #\((?:\.REPAIR1387\(1\),)?(?:\.SHARE_CLEAN\(1\),)?\.WIDTH\((\d+)\),\.BASE\(18'h([0-9a-f]+)\)",live).groups()
    if '.mx_192(' not in live.split(' snapshot(')[1].split(');')[0]:
        tb=tb.replace(".mx_192(1'b0),","")
    tb=tb.replace('WIDTH(12),.BASE(0)',f"WIDTH({width}),.BASE(18'h{base})")
    if alias:
        assert ".mx_192(1'b0)" in tb and "mx_192 ? 18'h2000 : BASE" in (folder/'nes_chr_snapshot.sv').read_text()
        tb=tb.replace(".mx_192(1'b0)",".mx_192(1'b1)")
        base='2000'
    tb=tb.replace("18'h345",f"18'h{int(base,16)+0x345:x}")
    if hook:tb=hook(tb)
    spi.run(name,folder,'snapshot1372_tb',tb,'nes_domain_reset124 nes_native_mailbox206 nes_e9_scan914 nes_plan_batch206 nes_capture_lease201 nes_chr_snapshot nes_native_export203',OUT=root)
    print('PASS',name,flush=True)

if __name__=='__main__':
    root=OUT/sys.argv[1]
    for arg in sys.argv[2:]:
        if arg=='alias':
            for phase in (1,2):
                for early,src in enumerate((RTL/'fit/inputs',root/TREE)):
                    test(root,src,f'export-mxr192-{phase}-{early}',early,phase,True)
        elif arg=='family':
            from audit_boards1366 import folder
            for k in ('mxr','191','sh2u'):
                before=RTL/'fit/inputs' if k=='mxr' else folder(k)/'inputs'
                after=root/TREE if k=='mxr' else root/'candidates/debug'/k
                for phase in (1,2):
                    for early,src in enumerate((before,after)):
                        test(root,src,f'export-{k}-{phase}-{early}',early,phase)
        elif arg=='lease':
            for phase in (1,2):
                for early,folder in enumerate([RTL/'fit/inputs',root/TREE]):
                    test(root,folder,f'lease-{phase}-{early}',early,phase)
        elif arg=='guards':
            for name in CARTS:mixed_path(root,name)
            boundary(root)
            shutil.copyfile(RTL/'kuro-gameplay.bin',root/'kuro-gameplay.bin')
            spi.checkpoint(OUT=root,CARTS={TREE:CARTS['mx195s']},cart_name=TREE,scene='kuro',words=2146)
            print('PASS guards',flush=True)
        else:
            key,phase=arg.split(':')
            sample(root,key,int(phase))
