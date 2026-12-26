# SPDX-License-Identifier: MIT
"""Sweep the true 1379 CHR release boundary against the two recorded uploads."""
from arm_fps1381 import OUT,RTL
import tail_fps1379 as tail
from unittest.mock import patch

def run():
    dest=OUT/'lease'
    dest.mkdir(exist_ok=True)
    simulate=tail.spi.run
    def edge(case,src,top,tb,files,**kw):
        assert src==RTL/tail.TREE
        tb=tb.replace('integer first_store,stamp,','integer skew,first_store,stamp,')
        tb=tb.replace('for(phase=0;phase<2;phase++)begin',
                      'for(phase=0;phase<2;phase++)for(skew=4097;skew<=4098;skew++)begin')
        tb=tb.replace('first_store+440000','1082680-skew').replace('first_store+439999','1082680-skew-1')
        tb=tb.replace('if(frame==3)restart[i]<=stamp;', 'if(frame>=3)restart[i]<=stamp;')
        tb=tb.replace('stamp<4*(3*89342+2650)','stamp<4*((skew==4097?4:3)*89342+2650)')
        tb=tb.replace('if(restart[j]!=4*(3*89342+7*341+257) || started[j]!=2)',
                      'if(j==1 && (restart[j]!=1082680+(skew==4097 ? 357368:0) || started[j]!=2))')
        tb=tb.replace('if(index!=(scene+1)*4096 || active_vec!=7 || lease_vec!=0)',
                      'if(index!=(scene+1)*4096 || !active_vec[1] || lease_vec[1])')
        tb=tb.replace('for(integer j=0;j<3;j++)begin','for(integer j=1;j<2;j++)begin')
        tb=tb.replace('if(dropped[0]!=1 || dropped[1]!=0 || dropped[2]!=1)', 'if(dropped[1]!=0)')
        tb=tb.replace('SUMMARY scene=', 'SUMMARY lead=%0d scene=').replace('restart=%0d",scene','restart=%0d",skew,scene')
        # Stop at the first accepted 7:257 after retirement. Paths 0 and 2
        # are the original negative controls, not a second input source.
        result=simulate(case,src,top,tb,files,pins=kw['pins'],OUT=dest)
        assert result.count('SUMMARY lead=')==8
    with patch.object(tail.spi,'run',edge):
        tail.check(RTL,'late')
if __name__=='__main__':run()
