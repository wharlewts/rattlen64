"""Replay the fixed dirty LW controls before and after the Repeat overlay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from prove_cached import diagnose
from run_clean_miss import HERE, ROOT, mutate, tree_digest
from run_repeat_lw import FAULTS

BASE = 'bf20ceca6ba64ddfcae62a6e7902a94bec0dbf6de4fd700cf2c3dd3cf9da74c9'
PATCHED = '252d6fb6be72bcb399c0e72b5d85d6d4b941984d17a5dccf7d5ecb152a429b5a'
OVERLAY = 'fc559d69917062d1634eedde36b77864ba329bcd6c1d112c2eea5a9f0bb95284'


EXTENDED = '25fd80471c5fb3737207138e5ea00e7d436622f2b95467716226fe4ca8668840'
PATHS = 'c2f60579a5dc9edf4a83d477b5ed297d18b1fd8a45a47ffd273c48eb3e7d22db'


PRESERVED = 'd143059bae1f1d5b26a96e8a6a40d25b8271feb71178ef0575be5f901a7e4b86'
PRESERVE_PATCH = 'ef9058a3a124b91af0504bef0b2c761bf38ce2f605aeb50fc8023d28baffb945'


MASKED = '249596f47f7bf1b6f98a6e81340e8c0e185a8d3ce1d9b3dda6be9bc6eaddc40f'
MASK_PATCH = '0cb38502406944e101b10dea80598723d55d266347b4285c136ec637b7de499d'

SILICON_FIXES = '4acbc2cea9c1838d89b90cfd5f298c279beb252762d15db0bf40ba750c6ec55e'
SILICON_PATCH = '73c8072bb3eb2e18e659ae67ab91b6e9df0f3fc7223e91ba473ab0807975dee1'

M1_STRICT_WAVE2 = '70b61b7588c04916bd22dde32b19f0355729b9d65d2458c3f9734fcd7543e497'
M1_STRICT_WAVE2_PATCH = '2a3082848d95e4ce1d08c25974c3320861a50b5042b4c8c0f2f52251233d1a3c'

FULL_100PCT_CONTRACTS = '6d283c9365d0b1d0b0483edece8ad98ca4de32038cebc2426a3133bf1c0cc3fe'
FULL_100PCT_CONTRACTS_PATCH = 'fc64b65e75e6a9b8c44e85386bc6c1c7c3486d6135b7382c796584716b5b57ad'

WAVE3_SILICON_TIER1_MUT = '00190a2a428d7ef8128e5e219069c6c87ef3e1616f760a249385b3e87a1112d9'
WAVE3_SILICON_TIER1_MUT_PATCH = '83193668998a382289b1295158f200b486c4fc6c0c499ab7910f53181cebb98f'

WAVE4 = '03e12905994bf8e5e6cbe19e044d79e50f4a2be8ffc87672d84db4bfa370ec9a'
WAVE4_PATCH = 'f3c9c863bc6285856fddc07294be333a821eaa1c7ec673d5c6fa4ccd30efd283'

WAVE4_HARDENED = '74a4bc9583727d12fc7597d25fbbb7a9d2c8605ea763dc529dd5d5f5afbc8e54'
WAVE4_HARDENED_PATCH = 'c2006bbaf6bd44c6e326c2f66da8facea0c18fd6efd2516a0ef418f8ad6ffdbb'

WAVE5 = 'd36136f8f2fc646ac8d0fde0bf4e99d10efc320cd5014aa1e404ebfad761a9d1'
WAVE5_PATCH = '8e79bf0d26f1220677d715c28403847c500f925f329f137a760c1e98e020ec23'

WAVE9 = '8aa70139b0e0f138077eb2c33332ade823623864c50a8d086a19ebc995a69208'
WAVE9_PATCH = '97f6154234bfa8af60ba588ba85ec75e0d7efd71051208f74f9598e07ac22cdb'

SEEDED_REPLAY = '1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989'
SEEDED_REPLAY_PATCH = '63f97fde1b9988700797e8ca3e3a30db7f67731dcb968734b0ca8dda7474ed51'

TEXTURE_SAMPLING = '306be4642b5647d337148a570e97550b321fda499a0d029d019d7ff90cb25c7c'
TEXTURE_SAMPLING_PATCH = '1b0c9e13878faba509d5ada4e47d84a3fa97dd3f4f8ec97faf4f766451be43a1'

CONTRACT_HARDENING = '833bf7c94fa3ada82e6b4709760e4719e851f60ab13de9f2817e95b2a63ca4dc'
CONTRACT_HARDENING_PATCH = '16f605639cb0228efc08582131b7d74aa0fd06d4848f45b545b27b8980654432'

RDP_SHADING = 'c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372'
RDP_SHADING_PATCH = '2922339a85ff6da37c500fcc3feef3062ec392584152e3bdfff466dd2d7747e9'

FLASHRAM_VIBANK = '087b685adb17c5cc12fbbc5ed39a659b7a401dff0fa8793e7aa54306870bdf0e'
FLASHRAM_VIBANK_PATCH = '15e7eed81071bbf76ef27da62359bfdf8e1cf5176f3a4febe2d9a0e404cdfb92'

VERSIONS = (BASE, PATCHED, EXTENDED, PRESERVED, MASKED, SILICON_FIXES, M1_STRICT_WAVE2, FULL_100PCT_CONTRACTS, WAVE3_SILICON_TIER1_MUT, WAVE4, WAVE4_HARDENED, WAVE5, WAVE9, SEEDED_REPLAY, TEXTURE_SAMPLING, CONTRACT_HARDENING, RDP_SHADING, FLASHRAM_VIBANK)
DIFFS = (('repeat-step', OVERLAY), ('repeat-paths', PATHS),
         ('repeat-preserve', PRESERVE_PATCH), ('repeat-mask', MASK_PATCH),
         ('silicon-fixes', SILICON_PATCH), ('m1-strict-wave2', M1_STRICT_WAVE2_PATCH),
         ('full-100pct-contracts', FULL_100PCT_CONTRACTS_PATCH),
         ('wave3-silicon-tier1-mut', WAVE3_SILICON_TIER1_MUT_PATCH),
         ('wave4-cic6105-watchlo-rdpbounds', WAVE4_PATCH),
         ('wave4-functional-contracts', WAVE4_HARDENED_PATCH),
         ('wave5-functional-contracts', WAVE5_PATCH),
         ('wave9-core', WAVE9_PATCH),
         ('seeded-replay', SEEDED_REPLAY_PATCH),
         ('texture-sampling', TEXTURE_SAMPLING_PATCH),
         ('contract-hardening', CONTRACT_HARDENING_PATCH),
         ('rdp-shading', RDP_SHADING_PATCH),
         ('flashram-vibank', FLASHRAM_VIBANK_PATCH))


def change_version(tree, start, end):
    """Apply only adjacent recorded transitions, checking the source at each end."""
    i, j = VERSIONS.index(start), VERSIONS.index(end)
    if abs(i - j) != 1 or tree_digest(tree) != start:
        raise ValueError('unexpected Repeat input')
    name, digest = DIFFS[min(i, j)]
    data = (HERE / (name + '.patch')).read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('overlay changed')
    flags = ['--reverse'] if i > j else []
    subprocess.run(['git', 'apply', '--no-index', *flags], input=data, cwd=tree.parent, check=True)
    if tree_digest(tree) != end:
        raise ValueError('unexpected Repeat output')


def apply_paths(tree, reverse=False):
    start, end = (EXTENDED, PATCHED) if reverse else (PATCHED, EXTENDED)
    change_version(tree, start, end)


def materialize(work, version, root=ROOT):
    """Produce an isolated recorded source from any recorded snapshot."""
    tree = work / 'crates'
    shutil.copytree(root / 'crates', tree, ignore=shutil.ignore_patterns('target'))
    i = VERSIONS.index(tree_digest(tree))
    target = VERSIONS.index(version)
    while i != target:
        j = i + (1 if i < target else -1)
        change_version(tree, VERSIONS[i], VERSIONS[j])
        i = j
    return tree


def sources(work, root=ROOT):
    single = materialize(work / 'after', PATCHED, root)
    base = work / 'before' / 'crates'
    shutil.copytree(single, base)
    change_version(base, PATCHED, BASE)
    return base, single


def preserve_tree(work):
    return materialize(work, PRESERVED)


def prove(source, label, jobs, logs):
    name = label.removeprefix('before-')
    with tempfile.TemporaryDirectory(prefix='repeat-proof-') as work:
        crates = Path(work) / 'crates'
        shutil.copytree(source, crates)
        owner = name
        if name in FAULTS:
            file, old, new, _ = FAULTS[name]
            path = crates / file
            path.write_text(mutate(path.read_text(), old, new))
            owner = file.split('/')[0]
        env = dict(os.environ, ANTT_CACHE_DIR=str(Path(work) / 'fresh'), RAYON_NUM_THREADS=str(jobs))
        result = subprocess.run(['cargo-rattle', 'prove', '-j', str(jobs), '--no-unfold', '--no-cache'],
                                cwd=crates / owner, env=env, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=900)
        (logs / (label + '.log')).write_text(result.stdout)
        try:
            expected_success = name not in FAULTS or label == 'before-bypass-mi'
            return diagnose(owner, expected_success, result.returncode, result.stdout)
        except ValueError as exc:
            raise ValueError(f'{label}: {exc}, inspect the private log') from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--logs', type=Path, required=True)
    args = parser.parse_args()
    if min(args.workers, args.jobs) < 1:
        parser.error('positive worker and job counts required')
    args.logs.mkdir(parents=True, exist_ok=False)
    report = dict(base=BASE, overlay=OVERLAY, tree=PATCHED)
    with tempfile.TemporaryDirectory(prefix='repeat-sources-') as directory:
        before, after = sources(Path(directory))
        with ThreadPoolExecutor(args.workers) as pool:
            for group, names in [('baseline', ['before-n64', 'cache', 'n64']),
                                 ('faults', ['before-bypass-mi', *FAULTS])]:
                tasks = {n: pool.submit(prove, before if n.startswith('before-') else after,
                                        n, args.jobs, args.logs) for n in names}
                report[group] = {n: task.result() for n, task in tasks.items()}
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
