# SPDX-License-Identifier: MIT
"""Use the same address pins for the final tile strobe and the OAM stream."""
import sys
from pathlib import Path
from report_nes_residency1205 import load_pages,scene,P,rows
import test_nes_list1241 as old

tb=old.tb


def inputs(wd,b):
    old.inputs(wd,b)
    pages, oracle, hashes=load_pages(P)
    assert pages==oracle
    _,_,side=scene(P,oracle,hashes)
    for p in (6,24):
        folder=tb.CPU/f"s1-p{p}-c1"
        events=rows(folder/"events")
        trace=(folder/"list.log").read_text().splitlines()
        polls={g:t for g,t,op,a,v in rows(folder/"access") if a==0x606c and op==1 and v==1}
        with (wd/f"oam{p}.txt").open("w") as f:
            for event,port in zip(events[-6:],rows(folder/"oam-port")[-6:],strict=True):
                g,n,first,_,last,_=port
                beats=[tuple(map(int,r.split()[2:])) for r in trace if r.startswith(f"{g} O ")]
                assert g==event[0] and len(beats)==n and last<polls[g]<event[6]
                assert beats[0][0]==first and beats[-1][0]==last
                assert bytes(v for _,v in beats)==side[g][1][:n]
                # Four clocks of source read, four of destination write.
                delta=305881-event[2]
                print(g,n,first-4+delta,polls[g]+delta,file=f)
                for t,v in beats:
                    print(t-4+delta,v,file=f)


def bench(b):
    return tb.patch(old.bench(b),
        ("integer kd,nk,kg,ka,kv,kt,kk;", "integer kd,nk,kg,ka,kv,kt,kk,od,ot,oc,onum,oi,ov,og;"),
        ('   kd=$fopen(','''   od=$fopen(PHASE_PS?"oam6.txt":"oam24.txt","r");
   kd=$fopen('''),
        ("         address=24'h42a000+i;rd=0;repeat(3)step();", """         address=24'h42a000+i;rd=0;cart_addr=address;cart_rd=0;repeat(3)step();
         if(cart_hit)$fatal(1,"tile and OAM overlap");"""),
        ("         rd=1;step();i++;","         rd=1;cart_rd=1;step();i++;"),
        ("     if(tick>show_at || !covered", """     if($fscanf(od,"%d %d %d %d",og,onum,ot,oc)!=4 || og!=g || tick>ot)$fatal(1,"OAM timing");
     if(frame.cart.oam_done)$fatal(1,"premature OAM");
     while(tick<ot)step();
     for(oi=0;oi<onum;oi++)begin
       if($fscanf(od,"%d %d",kt,ov)!=2 || tick>kt)$fatal(1,"OAM data");
       while(tick<kt)step();
       cart_addr=24'h42a000+len+oi;address=cart_addr;rd=0;cart_rd=0;
       repeat(3)step();
       if(!cart_hit || !oe_n || cart_out!==ov[7:0] || frame.cart.oam_done)
         $fatal(1,"OAM %d %d %h expected %h hit=%d oe=%d",g,oi,cart_out,ov,cart_hit,oe_n);
       step();rd=1;cart_rd=1;repeat(4)step();
       if(frame.cart.oam_done!==(oi==onum-1))$fatal(1,"OAM receipt");
     end
     if(tick>oc)$fatal(1,"OAM overrun");
     while(tick<oc)step();
     fetch('h606c,v1);
     if(v1!==1)$fatal(1,"missing OAM receipt");
     $display("OAM1242 %d %d %d %d %d",g,onum,ot,oc,show_at);
     if(tick>show_at || !covered"""))


if __name__=="__main__":
    tb.ROOT=old.ROOT
    tb.ELF=old.prior.prior.prior.block.prior.parent.ELF
    old.prior.issue=old.predict
    tb.inputs=inputs
    tb.bench=bench
    # A concurrent full fitter run may exceed the legacy 600 s host
    # timeout. Keep simulated clocks and all in-game deadlines unchanged.
    import test_nes_game1223 as game
    native=game.hw.run_process
    def run_process(exe,args,folder,log,timeout=90):
        return native(exe,args,folder,log,1800 if "local1220_tb" in args else timeout)
    game.hw.run_process=run_process
    tb.run()
