from prepare_jump1098 import OUT
from probe_exrom1086 import games,run_script

if __name__=="__main__":
    for frame in (310,1800,3600):
        key="jump2" if frame==310 else f"late{frame}"
        trace=run_script(key,games()["jump2"],"jump1098",OUT,START=frame)
        print(key,"CHR writes",sum(row.startswith(b"6 ") for row in trace.splitlines()))
        assert trace.splitlines()[-1]==f"5 {frame+8:x} 0".encode()
