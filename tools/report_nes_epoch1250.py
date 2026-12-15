# SPDX-License-Identifier: MIT
"""Reject mixed replay inputs. Keep collector clocks separate from Mesen's clock."""
from pathlib import Path
import csv,json,hashlib,sys
from arm_nes_epoch1250 import W,ELF

def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()

def report(core,spi,cpu,chain):
    phases={}
    sizes=json.loads((spi/"blocks.json").read_text())
    assert sum(map(len,sizes))==67 and len((spi/"rx.txt").read_text().splitlines())==205
    assert "SPI1250 PASS" in (spi/"vsim.log").read_text()
    pages=b"".join(bytes.fromhex((cpu/str(g)/"page.hex").read_text()) for g in (970,972))
    assert len(pages)==16384 and pages==bytes.fromhex((W/"arm03/proof.hex").read_text())
    maps=[hashlib.sha256(pages[i:i+4096]).hexdigest() for i in range(0,len(pages),4096)]
    assert maps[0]==maps[1] and len(set(maps))==3
    for lead in (6,24):
        log=(core/f"game-{lead}.log").read_text()
        assert "DIFF1250" not in log and "** Fatal" not in log
        def rows(tag):
            return [list(map(int,l.split()[2:])) for l in log.splitlines() if l.startswith("# "+tag+"1250 ")]
        free=rows("FREE")
        assert [x[0] for x in free]==list(range(4)) and max(x[1] for x in free)<=35102
        assert [x[1] for x in rows("FULL")]==[1,2,1,2]
        sent,received,prg,dmc,reads,writes=rows("PASS")[0]
        assert sent==received==1209 and writes==16384 and prg and dmc
        wd=chain/str(lead)
        switches=[r.split() for r in (wd/"switch.log").read_text().splitlines()]
        assert [r[0] for r in switches][-7:]==["grant","verify","second_stop","fallback","grant","verify","resume"]
        pcs=[l.split()[0] for l in (wd/"passes.log").read_text().splitlines()]
        assert pcs.count("8000")==1 and pcs.count("9b00")==2 and pcs[-1]=="a000"
        screens=[]
        marks=[int(switches[-5][2])]
        for first in (970,972):
            arm=cpu/str(first)
            folder=wd/str(first)
            a=(arm/"receipts.bin").read_bytes()
            assert a==(folder/"receipts.bin").read_bytes()
            with (folder/"window.csv").open() as f:events=list(csv.DictReader(f))
            if first==972:
                marks.extend(int(e["clock"]) for e in events if e["event"]=="load" and e["index"]=="1")
            assert len(a)==12*sum(e["event"]=="ack" for e in events)
            for gen in (1,2):
                show,ack=[e for e in events if e["g"]==str(gen) and
                    (e["event"]=="reveal" or (e["event"]=="ack" and e["value"]=="1"))]
                assert 225<=int(show["line"])<=246 and show["frame"]==ack["frame"]
                assert show["event"]=="reveal" and int(ack["clock"])>int(show["clock"])
                if first==972:marks.append(int(ack["clock"]))
                g=first+gen-1
                screens.append(dict(source=g,generation=gen,release=free[g-970][1],
                    reveal_line=int(show["line"]),ack_line=int(ack["line"]),
                    display_frame=int(show["frame"]),ack_master=int(ack["clock"])))
        marks.append(int(switches[-1][2]))
        assert len(marks)==5 and marks==sorted(marks)
        parts=dict(zip(("stop_to_first_load","first_load_to_ack1","ack1_to_ack2","ack2_to_resume"),
                       [round((b-a)/21477.272,4) for a,b in zip(marks,marks[1:])],strict=True))
        phases[lead]=dict(replay_ms=parts,screens=screens,records=sent,prg=prg,dmc=dmc,
            second_stop_to_resume_master=int(switches[-1][2])-int(switches[-5][2]),
            old_entry_blocked=True,second_pair_no_console_reset=True)
    return dict(scope="Separate RTL, SPI, ARM and 65816 replays. Always-ready host for release. "
        "Scripted proof, permission, cancellation and modeled ARM lag. Not hardware FPS.",
        rtl_fit="1248 fit02 reused",arm_sha256=sha(ELF),rom_sha256=sha(chain/"6/test.sfc"),
        blocks=list(map(len,sizes)),payload_bytes=list(map(sum,sizes)),maps_sha256=maps,
        receipts=sum((cpu/str(g)/"receipts.bin").stat().st_size//12 for g in (970,972)),
        phases=phases,actual_sd_menu_scanout=False,hardware_build=False)
if __name__=="__main__":
    data=report(*map(Path,sys.argv[1:]))
    Path("analysis/nes-window1250.json").write_bytes((json.dumps(data,indent=2)+"\n").encode())
    print(data["receipts"],[p["second_stop_to_resume_master"] for p in data["phases"].values()])
