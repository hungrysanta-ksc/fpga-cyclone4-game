"""Compare the shipped mapper with the reference trace, then restore the actual game CPU."""
import subprocess
import tempfile
from pathlib import Path
from check_ff3_checkpoint_rtl import BIN
from prepare_cart_state1059 import OUT as CARTS
from probe_exrom1072 import OUT, ROOT
from test_cart_resume1059 import run

def test():
    board=CARTS/"board-5"
    with tempfile.TemporaryDirectory(prefix="exrom-pins-") as temp:
        work=Path(temp)
        (work/"imports.sv").write_text("import regs_savestates::*;")
        for tool,args in (("vlib",["work"]),("vlog",["-mfcu","-sv",board/"rtl/regs_savestates.sv",
                 "imports.sv",board/"cart_nrom.sv",ROOT/"tests/nes-functional/exrom1072_tb.sv"]),
                 ("vsim",["-c","-L","altera_mf_ver","exrom1072_tb","+trace="+str(OUT/"tenchi2.trace"),
                 "-do","onerror {quit -code 1}; run -all; quit -f"])):
            log=OUT/("pins-"+tool+".log")
            with log.open("wb") as f:
                subprocess.run([BIN/(tool+".exe"),*args],cwd=work,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=180)
            assert "** Fatal" not in log.read_text(errors="replace")
        assert "PASS Tenchi2 MMC5 pins" in log.read_text(errors="replace")
    run(5,tenchi2=True)
    run(5,tenchi2=True,opening=True)

if __name__=="__main__":
    test()
