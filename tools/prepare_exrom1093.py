"""Generate one large-CHR plan/reader path for the 1 MiB ExROM group only."""
from pathlib import Path
from prepare_cart1092 import OUT as BASE

OUT=BASE.with_name("nes-cart1093")
SRC=BASE/"ex5"


def widen(name):
    s=(SRC/(name+".sv")).read_text()
    def change(a,b,n=1):
        nonlocal s
        assert s.count(a)==n,(name,a,s.count(a))
        s=s.replace(a,b)
    if name=="nes_e9_scan914":
        change("[13:0] tag","[15:0] tag")
        change("tag[13:8]<=data[5:0];matching<=matching&&data[7:6]==0;", "tag[15:8]<=data;")
    if name=="nes_plan_batch206":
        change("[13:0]","[15:0]",4)
        change("[111:0]","[127:0]")
        change("{data[5:0],alt_low}","{data,alt_low}")
        change("plan_tag[13:8]<=data[5:0];if(data[7:6]!=0)bad<=1;","plan_tag[15:8]<=data;",2)
        change("if(data[7:6]!=0)bad<=1;alt_index","alt_index")
    if name=="nes_tile205":
        change("[13:0]","[15:0]",5)
        change("[111:0]","[127:0]",3)
        change("[17:0]","[19:0]",2)
        change("14*lane+:14","16*lane+:16")
    if name=="nes_source_tile192":
        change("[13:0]","[15:0]",2)
        change("[111:0]","[127:0]")
        change("[17:0]","[19:0]",3)
        change("{4'h8,chr_addr}","{2'b10,chr_addr}",2)
        change("0x21ffff","0x2fffff")
    (OUT/(name+".sv")).write_text(s)


def vectors(name):
    # One real batch descriptor per observed (BG/OBJ, tag), including both
    # members of aliases. A separate directed test exercises mixed planes.
    rows=set()
    for line in (OUT/(name+".pins")).read_text().splitlines():
        frame,n,obj,addr,v=line.split()
        rows.add((int(obj),int(addr,16)>>4))
    (OUT/(name+".tiles")).write_text("".join(f"{o} {t:04x}\n" for o,t in sorted(rows)))


if __name__=="__main__":
    for mod in ("nes_e9_scan914","nes_plan_batch206","nes_tile205","nes_source_tile192"):
        widen(mod)
    for game in ("knight2","knight3","danpei2"):
        vectors(game)
