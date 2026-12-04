from probe_surom1085 import run_script, FOLDER
from prepare_cart1086 import OUT, CARTS, PREVIOUS
from zlib import crc32


if __name__=="__main__":
    for mapper, (_,_,stem,crc) in CARTS.items():
        rom=FOLDER/(stem+".nes")
        assert crc32(rom.read_bytes())==crc
        if mapper==10:
            data=run_script("gaiden",rom,"mmc4_1086",OUT)
            assert data.splitlines()[-1]==b"END 600"
        else:
            data=(PREVIOUS/"googoo.trace").read_bytes()
            assert data.splitlines()[-1]==b"END 3600"
        (OUT/f"{mapper}.trace").write_bytes(data)
        print(mapper,len(data))
