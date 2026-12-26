# SPDX-License-Identifier: MIT
"""Check both ARM links against the same CHR masks and board image."""
from arm_fps1380 import OUT,BASE
import verify_fps1373 as ref
import cross_fps1373 as cross
import loan_fps1373 as loans
from banks_fps1378 import compare_bank
import check_fps1368,check_logs1369,session_fps1368
from unittest.mock import patch
import sys,json
from run_nes_input_arm1192 import crc,REGS
from decode_cart1155 import decode

class Stamped(session_fps1368.Session):
    def transfer(self,u,pc,size,user):
        op=u.mem_read(u.reg_read(REGS[1]),1)[0]
        addr=u.reg_read(REGS[2])
        super().transfer(u,pc,size,user)
        if op==210 and self.index<=3:
            data=bytearray(u.mem_read(addr,8))
            data[5]|=(self.cursor,127 if self.cursor==1 else 20+self.cursor,40+self.cursor)[self.index-1]<<1
            data[7]=crc(data[1:7],8)
            u.mem_write(addr,bytes(data))

def inspect(*args,**kw):
    attach=ref_inspect(*args,**kw)
    def start(key,m,writer,out,video):
        finish=attach(key,m,writer,out,video)
        def end(scroll,geometry):
            count=m.u.mem_read(out+video['patch_count'],1)[0]
            if count==0 and geometry[6]:
                # Probe all enabled planes on the folded line. Do not
                # substitute reference pixels for the new implementation.
                assert len(geometry[6]) in (256,512) and set(geometry[6])=={geometry[5][0]}
                geometry[2]=[0x1e<<36 if q&(1<<49) else q for q in geometry[2]]
            result=finish(scroll,geometry)
            result['raw_output']=count
            return result
        return end
    return start
ref_inspect=ref.inspect_plans
def verify(root,task,edition=1380,baseline=BASE):
    if task=='checks':
        check_fps1368.checks(root,edition,baseline)
        check_logs1369.test(root,edition)
        with patch.object(session_fps1368,'Session',Stamped):
            session_fps1368.exercise(root,edition,baseline,True)
        for row in decode((root/'synthetic.bin').read_bytes(),board=160)['peaks']:
            g=row['frame']
            probe=row['input_probe']
            assert probe['fpga_ticks']==dict(offer_to_first_read=g,release_to_capture=127 if g==1 else g+20,capture_to_offer=g+40),row
    if task=='pixels':
        ref.inspect_plans=inspect
        for mode in ('debug','release'):
            data={k:ref.pixel(root,k,mode) for k in sorted(set(k for keys,_ in ref.cases.values() for k in keys))}
            assert len(data)==9 and ref.guards(root,mode)
            (root/('pixels-'+mode+'.json')).write_text(json.dumps(data,indent=2))
    if task=='banks':
        results={}
        for name,(keys,masks) in dict(ref.cases,boundary=(['u2970','u3000','u2985'],[255,0,0])).items():
            a=list(compare_bank(baseline,'debug',keys,masks))
            b=list(compare_bank(root,'debug',keys,masks))
            c=list(compare_bank(root,'release',keys,masks))
            full=list(compare_bank(root,'debug',keys,[255]*len(keys)))
            assert b==c
            for x,y,z in zip(a,b,full,strict=True):
                assert x['visible']==y['visible']==z['visible']
            results[name]=dict(before=a,after=b,full=full)
            print(name,[(r[-1]['tile_bytes'],r[-1]['output_wire_bytes']) for r in (a,b,full)],flush=True)
        (root/'banks.json').write_text(json.dumps(results,indent=2))
    if task=='cross':
        with patch.object(cross,'BASE',baseline):cross.main(root)
    if task=='loan':
        report={}
        for lag,after in [(2,-1),(100,-1),(100,60),(100,200),(250,0)]:
            pair=report[f'{lag}_{after}']={}
            for name,path in [('before',baseline),('after',root)]:
                v=pair[name]=loans.sequence(path,'debug',lag,after)
                assert v==loans.sequence(path,'release',lag,after)
            assert pair['before']['d1']==pair['after']['d1']
        for name in ('before','after'):
            assert len(set(x[name]['output'] for x in report.values()))==1
        (root/'loan.json').write_text(json.dumps(report,indent=2))
    print('PASS',task,flush=True)
if __name__=='__main__':
    for task in sys.argv[2:]:verify(OUT/sys.argv[1],task)
