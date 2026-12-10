"""Compare the original and guarded FF2 dividers across both CPU read edges."""
from prepare_cart1092 import OUT, PRIOR, ROOT
from test_cart1091 import simulate


def battle(tb):
    return tb[:tb.index("reg [63:0] reason;")]+(ROOT/"tests/nes-functional/ff2_bank1092.svh").read_text()


if __name__=="__main__":
    for fix in (False,True):
        simulate("ff2",True,board_path=OUT/"sx16" if fix else PRIOR/"ff2",output=OUT,
                 fixture=lambda tb:battle(tb).replace("FIX=1",f"FIX={int(fix)}"),log_name=f"bank{int(fix)}")
    simulate("ff2",True,board_path=OUT/"sx16",output=OUT)
