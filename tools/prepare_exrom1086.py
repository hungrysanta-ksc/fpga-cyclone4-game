"""Build the large ExROM pin test cartridge. Not yet an SD loader profile."""
from prepare_voyage1073 import replace
from prepare_voyage1077 import OUT as BASE
from probe_exrom1086 import OUT


def cartridge(hold_status=True):
    text = (BASE / "board/cart_nrom.sv").read_text()
    for old, new in [
        ("wire [17:0] chr, prediction;", "wire [19:0] chr, prediction;"),
        ("nes_exrom_voyage1073 extension(", "nes_exrom_voyage1073 #(.LARGE_CHR(1),.SCANLINE_IRQ(1)) extension(.irq(irq),"),
        ("assign irq=0;", ""),
    ]:
        text = replace(text, old, new)
    if hold_status:
        # cart_ce samples $5204 and acknowledges the IRQ. Until cpu_ce,
        # leave that byte on the NES open bus instead of driving bit 7 low.
        text = replace(text, "|| cpu_override;", "|| (cpu_override && (prg_ain!=16'h5204 || prg_read));")
    return text


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cart_nrom.sv").write_text(cartridge())
