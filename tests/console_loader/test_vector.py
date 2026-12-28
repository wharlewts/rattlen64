"""Run assembled IMEM fragments against the repository RSP Rust subset."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

from test_cop import assemble, MODEL, ATTRIBUTES

TEST = """
use rsp::Rsp;

fn execute(r: &mut Rsp, code: &[u8]) {
    r.imem.fill(0);
    r.imem[..code.len()].copy_from_slice(code);
    r.set_pc(0);
    r.broke = false;
    r.unhalt();
    r.run(64);
    assert!(r.broke && r.halted);
    assert_eq!(r.pc as usize, code.len());
}

fn main() {
    let mut r = Rsp::new();
    let (dirty, rest) = include_bytes!("vector.bin").split_at(42 * 4);
    let (clean, inspect) = rest.split_at(39 * 4);
    r.dmem.fill(255);
    r.vco = 65535;
    r.vcc = 65535;
    r.vce = 255;
    execute(&mut r, dirty);
    assert!(r.div_dp && r.div_out != 0x7fff);
    execute(&mut r, inspect);
    assert_eq!(r.dmem[..512], [255;512]);
    assert_eq!(r.dmem[512..544], [255;32]);
    assert_eq!(r.dmem[544..560], [255,254].repeat(8));
    assert_ne!(r.read_dmem_u16(560), 0x7fff);
    assert!(!clean_vector_valid(&r.dmem[..576]));
    let mut receipts = r.dmem[..576].to_vec();
    execute(&mut r, dirty);
    execute(&mut r, clean);
    for image in [None, Some(inspect), Some(inspect)] {
        if let Some(code) = image {
            r.dmem[..576].fill(255);
            execute(&mut r, code);
            assert!(clean_vector_valid(&r.dmem[..576]));
            receipts.extend_from_slice(&r.dmem[..576]);
        }
        assert_eq!(r.vpr, [[0;8];32]);
        assert_eq!((r.acc_hi,r.acc_mid,r.acc_lo), ([0;8],[0;8],[0;8]));
        assert_eq!((r.div_dp,r.div_in,r.div_out), (false,0,0x7fff));
        assert_eq!((r.vco,r.vcc,r.vce), (0,0,0));
    }
    for i in 0..576 {
        r.dmem[i] ^= 1;
        assert!(!clean_vector_valid(&r.dmem[..576]));
        r.dmem[i] ^= 1;
    }
    std::fs::write("receipts.bin", receipts).unwrap();
}
"""


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    code = assemble(out, 'vector')
    assert len(code) == 124 * 4
    assert hashlib.sha256(code).hexdigest() == (
        "97048e930e2d5a73f6909ee072a303e97e4e3b5e9dd86883d3137490ae943126")
    for name in ('bits', 'rsp'):
        folder = out/name
        folder.mkdir()
        for src in Path('crates', name, 'src').glob('*.rt'):
            lines = src.read_text().splitlines()
            rust = '\n'.join(line for line in lines if not line.strip().startswith(
                ('#![', 'ghost {', 'ensures {')))
            (folder/(src.stem + '.rs')).write_text(rust)
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'test.rs').write_text(model[len(ATTRIBUTES):] + TEST)
    for name in ('bits', 'rsp', 'test'):
        args = ['rustc', '--edition=2021']
        if name != 'bits':
            args.extend(['--extern', 'rattlen64_bits=libbits.rlib'])
        if name == 'test':
            args.extend(['--extern', 'rsp=librsp.rlib', '-L', '.', 'test.rs'])
        else:
            args.extend(['--crate-name', name, '--crate-type=lib', name+'/lib.rs'])
        subprocess.check_call(args, cwd=out)
    subprocess.check_call(['./test'], cwd=out)
    print('vector skipped, clean, repeat and 576 mutations passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
