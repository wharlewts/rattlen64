"""Compose the A6 component simulations and check every mixed receipt."""
import os
from pathlib import Path
import subprocess
import sys

from test_cop import MODEL, ATTRIBUTES

# Directory, record length, first valid record index, file stem.
PARTS = [
    ('cpu', 272, 1, 'receipts'), ('cop', 272, 1, 'receipts'),
    ('core', 36, 1, 'cp'), ('tlb', 512, 1, 'receipts'),
    ('cop', 12, 1, 'link_cases'), ('core', 4096, 1, 'cache'),
    ('sp', 16, 1, 'receipts'), ('vector', 576, 1, 'receipts'),
    ('dp', 4, 2, 'receipts'), ('io', 60, 2, 'receipts'),
    ('ram', 12, 1, 'receipts'),
]


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    skipped, clean = bytearray(), bytearray()
    for name, size, index, stem in PARTS:
        folder = out/name
        if not folder.exists():
            script = Path(__file__).with_name(f'test_{name}.py')
            subprocess.check_call([sys.executable, '-B', script, folder])
        records = (folder/f'{stem}.bin').read_bytes()
        skipped.extend(records[:size])
        clean.extend(records[size*index:size*(index+1)])
    assert len(skipped) == len(clean) == 5868
    (out/'skipped.bin').write_bytes(skipped)
    (out/'clean.bin').write_bytes(clean)
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + DRIVER)
    subprocess.check_call(['rustc', '-O', '--edition=2021', out/'model.rs', '-o', out/'model'])
    subprocess.check_call([out/'model'])


DRIVER = """
fn main() {
    let dirty = include_bytes!("skipped.bin");
    let clean = include_bytes!("clean.bin");
    assert!(skipped_valid(dirty, 4));
    assert!(!skipped_valid(clean, 4));
    assert!(!skipped_valid(dirty, 8));
    for n in 0..5868 { assert!(!skipped_valid(&dirty[..n], 4)); }
    for off in (0..5868).step_by(4) {
        let mut r = *dirty;
        for b in &mut r[off..off+4] { *b ^= 255; }
        assert!(!skipped_valid(&r, 4), "accepted corrupted word at {off}");
    }
    for mask in 0u32..4096 {
        let mut r = *clean;
        for (bit, range) in [(0,0..272), (1,544..580), (2,580..1092),
            (3,272..528), (3,536..544), (4,528..536), (5,1092..1104),
            (6,1104..5200), (7,5200..5216), (8,5216..5792), (9,5792..5796),
            (10,5796..5856), (11,5856..5868)] {
            if mask & (1 << bit) != 0 {
                r[range.clone()].copy_from_slice(&dirty[range]);
            }
        }
        assert_eq!(clean_failures(&r, 4), mask);
        assert_eq!(skipped_valid(&r, 4), mask == 4095);
    }
    for n in 0..5868 { assert_eq!(clean_failures(&clean[..n], 4), u32::MAX); }
    assert_eq!(clean_failures(&[0;5869], 4), u32::MAX);
    assert_eq!(clean_failures(clean, 8), 2048);
    println!("4096 mixed profiles, length and extent checks passed");
}
"""

if __name__ == '__main__':
    check(Path(sys.argv[1]))
