"""Summarize the four trace replays and the two measured whole-board candidates."""
import json
import re
from hashlib import sha256
from pathlib import Path
from check_ff3_sd1043 import Machine, fat16
from probe_mixed1067 import ROOT, OUT


def passed(path, text):
    log = path.read_text(errors="replace")
    assert text in log and "# Errors: 0," in log, path


def main():
    games = json.loads((OUT/"reference.json").read_text())
    result = {"physical": {"ff12_slot1_1066": "user confirmed"},
              "reference_and_rtl": games, "board_fit": {}}
    for mode in ("debug","release"):
        machine=Machine(OUT.parent/"nes-ff12-1066"/mode/"link/src",fat16())
        for game in games.values():
            rom=Path.home()/"Downloads/test"/game["name"]
            machine.u.mem_write(0x0807fc00,bytes.fromhex(game["header"]))
            board_id=machine.call("nes_image_id",0x0807fc00,rom.stat().st_size)
            assert board_id==0
            game.setdefault("1066_board_id",{})[mode]=board_id
    for number, game in games.items():
        trace = (OUT/f"cart-{number}.trace").read_bytes()
        assert sha256(trace).hexdigest() == game["trace_sha256"]
        passed(OUT/f"rtl-{number}.log",
               f"# PASS mapper={number} writes={game['writes']} reference_addresses=2880")
        game["bus_address_comparisons"] = 2880
        if number not in ("191", "192"):
            continue
        count = 2048 if number=="191" else 4096
        passed(OUT/f"tile-{number}.log","# PASS mixed tile")
        passed(OUT/f"shadow-mixed_tile1067_tb-{number}.log","# PASS mixed tile")
        passed(OUT/f"shadow-mixed_snapshot1067_tb-{number}.log",f"bytes={count}")
        words = 2658-(8192-count)//8
        passed(OUT/f"resume-{number}-vsim.log",f"# PASS cartridge CPU resume 64 fetches and {words} words")
        game.update(chr_banks_exercised=256, chr_ram_bytes_checked=count,
                    checkpoint_words=words, post_restore_fetches=64)
        for version in ("fit", "fit-shadow"):
            folder = OUT/f"{version}-{number}"
            log = (folder/"fit.log").read_text(errors="replace")
            match = re.search(r"requires (\d+) LABs.*only (\d+) LABs", log)
            assert match and not (folder/"board.sta.summary").exists(), folder
            report = (folder/"board.fit.rpt").read_text(errors="replace")
            summary = (folder/"board.fit.summary").read_text(errors="replace")
            logic = re.search(r"Total logic elements : ([\d,]+)",summary)[1]
            result["board_fit"][f"{version}-{number}"] = dict(
                le=int(logic.replace(",","")),labs=int(match[1]),lab_limit=int(match[2]),
                m9k=int(re.search(r"; M9Ks +; (\d+) /", report)[1]),fit=False,sta=None)
    (ROOT/"analysis/nes-mixed1067.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())


if __name__=="__main__":
    main()
