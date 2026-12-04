"""Retest the final links with the 1096 ROM, menu and checkpoint cases."""
import json,runpy
from prepare_exrom1097 import OUT,ROOT
import check_exrom1096 as checks

if __name__=="__main__":
    assert (OUT/"loader.log").read_text(errors="replace").count("# PASS ExROM")==2
    checks.OUT=OUT
    report={mode:checks.audit(mode) for mode in ("debug","release")}
    (OUT/"arm.json").write_text(json.dumps(report,indent=2)+"\n")
    import prepare_exrom1096 as base
    base.OUT=OUT
    runpy.run_path(str(ROOT/"tools/check_exrom1096_resume.py"))
