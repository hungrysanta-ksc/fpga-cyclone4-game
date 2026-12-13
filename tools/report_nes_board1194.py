# SPDX-License-Identifier: MIT
"""Attach fitted inputs and checked E0 bus transcripts to the area comparison."""
import argparse
import json
from pathlib import Path

from report_nes_board1193 import row_resources, source_hashes
from report_nes_shared1191 import digest


def fitter_errors(directory):
    text = (directory / 'output_files/board.fit.rpt').read_text(errors='replace')
    return [line.strip() for line in text.splitlines() if line.startswith('Error (')]


def compare(reference, selected):
    before, after = source_hashes(reference), source_hashes(selected)
    return {name: after.get(name) for name in sorted(set(after) | set(before)) if
            before.get(name) != after.get(name)}


def passes(infile, marker):
    log = infile.read_text(errors='replace')
    hits = [line.strip('# ') for line in log.splitlines() if marker in line]
    if len(hits) != 1 or 'Errors: 0,' not in log:
        raise ValueError(f'Failed or incomplete evidence in {infile}')
    return {'result': hits[0], 'sha256': digest(infile)}


def generate(root, folder, test):
    reference = root / 'nes-board1193/fit03'
    exp = root / 'nes-board1194'
    selected = exp / folder
    cases = {'1193': reference,
             'E0_per_byte_owners_only_with_RAM_reallocation': exp / 'area01',
             'early_with_duplicated_map_memory': exp / 'fit01',
             'early_with_single_map_read_port': exp / 'fit02',
             'rejected_byte_port_mailbox_per_byte_owners': exp / 'fit04',
             'rejected_byte_port_mailbox_checked_bank': exp / 'fit05',
             'checked_E0_owner_reuses_one_M9K': exp / 'fit06',
             'early_exporter_before_deferred_rejection': exp / 'fit07',
             'selected_early_exporter_checked_E0': selected}
    builds = {}
    for name, path in cases.items():
        data = row_resources(path)
        keep = ('device', 'status', 'le', 'comb', 'm9k', 'ff', 'comb_over',
                'fit_report_sha256', 'routed_sta_sha256', 'source_manifest_sha256')
        builds[name] = {key: data[key] for key in keep}
        builds[name]['errors'] = fitter_errors(path)
    previous = builds['1193']
    final = builds['selected_early_exporter_checked_E0']
    assert final['device'] == previous['device']
    text = (selected / 'output_files/board.map.rpt').read_text(errors='replace')
    ram_lines = [line for line in text.splitlines() if '; M9K  ;' in line and
                 any(name in line for name in ('nes_e0_store1194:image|','transport|altsyncram:alternate',
                                                'bus|altsyncram:list_rom','compact|altsyncram:maps'))]
    assert len(ram_lines) == 4, 'Expected one compact map copy and three distinct single-block RAMs'
    # Only two synthesis attributes differ in these two memories. Their logical
    # clocking, addresses, initialization and read/write apertures must match.
    for file, old, new in [('nes_plan_batch206.sv', 'ramstyle="logic"', 'ramstyle="M9K, no_rw_check"'),
                           ('nes_sink_bus165.sv',' reg [7:0] list_rom',' (* romstyle="M9K" *) reg [7:0] list_rom')]:
        a = (reference/'inputs'/file).read_text()
        assert a.count(old) == 1 and a.replace(old, new) == (selected/'inputs'/file).read_text()
    result = {
        'builds': builds,
        'selected_changes_from_1193': compare(reference, selected),
        'RAM_report_rows': [' '.join(line.split()) for line in ram_lines],
        'physical_limits': {'net_comb_saved': previous['comb'][0] - final['comb'][0],
                            'routed_sta_available': final['routed_sta_sha256'] is not None},
        'RAM_ownership': {
            'E0': 'One true dual-port 32x8 M9K. Port A writes all 12 new ACK bytes or reads checker bytes. Port B reads the last valid snapshot. Partial receipts remain masked until all twelve pass.',
            'same_edge': 'First write concurrent with a visible snapshot goes to the other bank. Multiple validated publications before E0 ends reuse the writable bank. STOP and counter wrap keep the existing endpoint rules.',
            'other_memories': 'Alternate tile tag 8x14 uses its registered NES-clock read; writes take place in CAPTURE, before delivery. The 64x8 list ROM uses the existing registered cartridge address and identical initialization.',
            'list_hex_sha256': digest(selected/'inputs/list1186.hex'),
        },
        'e0_differential': passes(exp/test/'sim.log', 'PASS1194 E0 immutable snapshot'),
        'alternate_tags': [passes(exp/test/f'plan-{phase}.log', 'PASS569') for phase in (0, 1)],
        'source': {'new_endpoint': digest(selected/'inputs/nes_sink_spi165.sv'),
                   'E0_RAM': digest(selected/'inputs/nes_e0_store1194.sv')},
        'rejected_mailbox': 'The two mixed-width input word RAMs moved the elaborated CDC endpoints and increased combinational logic. The selected input mailbox, constraints and data pins are the 1193 implementation.',
    }
    for file in ('nes_native_queue1191.sv', 'cdc181.sdc', 'cdc576.sdc', 'list1186.hex'):
        assert digest(reference/'inputs'/file) == digest(selected/'inputs'/file)
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('probes', type=Path)
    p.add_argument('selected')
    p.add_argument('test')
    p.add_argument('out', type=Path)
    args = p.parse_args()
    report = generate(args.probes, args.selected, args.test)
    args.out.write_bytes((json.dumps(report, indent=2) + '\n').encode())
