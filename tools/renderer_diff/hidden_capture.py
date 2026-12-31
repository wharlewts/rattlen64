"""Export dual-renderer states from the pinned ParaLLEl-RDP Ninja build."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from threading import get_ident
import shlex
import subprocess

import hidden_oracle as oracle
from upstream_fill import ANGRYLION_REVISION, HERE, REVISION, git, replace_once


def prepare(source, out):
    header = git(source, 'show', 'HEAD:conformance_utils.hpp')
    hook = 'void Interface::notify_command(Op cmd_id, uint32_t, const uint32_t *words)\n{'
    header = replace_once(header, hook, '''static std::vector<uint32_t> capture_words[2];
void Interface::notify_command(Op cmd_id, uint32_t count, const uint32_t *words)
{
    auto &cmd = capture_words[current_context];
    cmd.insert(cmd.end(), words, words + count);''')
    # Consume exactly the original RNG sequence. Angrylion exposes capacity
    # for 8 MiB RAM and ParaLLEl allocates hidden storage for 4 MiB RAM.
    header = replace_once(header, 'v &= 0x03030303u;\n\t\trdram_reference[i] = v;\n\t\trdram_gpu[i] = v;',
                          '''v &= 0x03030303u;
        rdram_reference[i] = v;
        if (i < gpu.get_hidden_rdram_size() / 4)
            rdram_gpu[i] = v;''')
    (out / 'capture_utils.hpp').write_text(header)
    code = git(source, 'show', 'HEAD:rdp_conformance.cpp')
    code = replace_once(code, '#include "conformance_utils.hpp"',
                        '#include "capture_utils.hpp"\n#include "hidden_export.hpp"')
    start = 'if (index >= args.lo)\n\t\t{'
    code = replace_once(code, start, start + '\n\t\t\tsnapshot(state, true);')
    end = '\n\t\t\tstate.device->next_frame_context();\n\t\t}\n\t\telse'
    code = replace_once(code, end, '\n\t\t\tsnapshot(state, false);' + end)
    # Transfers have their own iteration loop and no initial clear.
    start = 'state.builder.set_texture_image(2 * 1024 * 1024 + rdram_offset'
    code = replace_once(code, start, '''static unsigned trial = 0;
    const auto id = "-" + std::to_string(trial++);
    if (trial <= 12)
    {
        for (auto &cmd : capture_words)
            cmd.clear();
        snapshot(state, true, id);
    }
    ''' + start)
    end = '\n\treturn true;\n}\n\nstatic bool run_conformance_load_tile(ReplayerState &state, const Arguments &args,\n'
    code = replace_once(code, end, '\n    if (trial <= 12) snapshot(state, false, id);' + end)
    start = 'if (!suite.func(state, cli_args))'
    code = replace_once(code, start, '''if (cli_args.suite.find("texture-load-") == 0)
                {
                    clear_rdram(*state.reference);
                    clear_rdram(*state.gpu);
                }
                ''' + start)
    (out / 'hidden_export.hpp').write_bytes((HERE / 'hidden_export.hpp').read_bytes())
    (out / 'capture.cpp').write_text(code)


def build_capture(source, build, out):
    # Reuse include paths and libraries without writing to the shared build.
    commands = subprocess.check_output(['ninja', '-t', 'commands', 'rdp-conformance'],
                                       cwd=build, text=True).splitlines()
    cpp = source / 'rdp_conformance.cpp'
    compile_cmd, = [shlex.split(line) for line in commands if line.endswith(str(cpp))]
    link_cmd = shlex.split(commands[-1])
    obj = compile_cmd[compile_cmd.index('-o')+1]
    if link_cmd[:2] != [':', '&&'] or link_cmd[-2:] != ['&&', ':']:
        raise ValueError('unexpected linker command')
    for argv in (compile_cmd, link_cmd[2:-2]):
        args = [a.replace(obj, str(out / 'capture.o')).replace(str(cpp), str(out / 'capture.cpp'))
                .replace('CMakeFiles/rdp-conformance.dir/link.d', str(out / 'link.d'))
                for a in argv]
        if 'rdp-conformance' in args:
            args[args.index('rdp-conformance')] = str(out / 'capture')
        else:
            args.insert(1, '-I' + str(source))
        with (out / 'commands.log').open('a') as log:
            print(shlex.join(args), file=log)
        subprocess.run(args, cwd=build, check=True)


def capture(binary, folder, suite, index):
    base = suite if suite.startswith('texture-load-') else f'{suite}-{index}'
    cache = folder / f'cache-{get_ident()}'
    cache.mkdir(exist_ok=True)
    env = dict(os.environ, RN_RDP_CAPTURE=str(folder / base), XDG_CACHE_HOME=str(cache),
               GRANITE_DEFAULT_CACHE_DIRECTORY=str(cache))
    args = [binary, '--suite', suite, '--range', str(index), str(index)]
    proc = subprocess.run(args, env=env, cwd=folder, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=180)
    (folder / (base + '.log')).write_bytes(proc.stdout)
    proc.check_returncode()
    return oracle.check_log(folder, base + '-0' if suite.startswith('texture-load-') else base)


def check_source(source):
    if (git(source, 'rev-parse', 'HEAD').strip() != REVISION or
            git(source / 'angrylion-rdp-plus', 'rev-parse', 'HEAD').strip() != ANGRYLION_REVISION):
        raise ValueError('wrong renderer revision')
    modules = git(source, 'submodule', 'status', '--recursive').splitlines()
    if not modules or any(not line.startswith(' ') for line in modules):
        raise ValueError('missing or modified renderer submodules')
    if git(source, 'status', '--porcelain', '--untracked-files=no', '--ignore-submodules=untracked'):
        raise ValueError('dirty renderer source')


def identity(source, build, out, vi):
    check_source(source)
    assets = [HERE / key for key in ('hidden_capture.py', 'hidden_export.hpp', 'hidden_oracle.py')]
    assets += [out / key for key in ('capture.cpp', 'capture_utils.hpp', 'capture')]
    assets += [build / key for key in ('librdp-utils.a', 'libalp-core.a', 'parallel-rdp/libparallel-rdp.a')]
    return dict(revision=REVISION, angrylion_revision=ANGRYLION_REVISION,
                inventory_sha256=oracle.INVENTORY_SHA, vi_sha256=oracle.digest(vi.read_bytes()),
                hashes={p.name: oracle.digest(p.read_bytes()) for p in assets})


def capture_all(binary, folder, names, jobs):
    def run(name):
        suite, index = name.rsplit('-', 1)
        try:
            return dict(log_sha256=capture(binary, folder, suite, int(index)), exit_code=0)
        except subprocess.CalledProcessError as exc:
            return dict(exit_code=exc.returncode)
        except subprocess.TimeoutExpired:
            return dict(error='timeout')
        except (ValueError, OSError):
            return dict(error='invalid or absent upstream result')
    requests = [n for n in names if not n.startswith('texture-load-') or n.endswith('-0')]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return dict(zip(requests, pool.map(run, requests)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'build', 'vi', 'archive', 'out'):
        parser.add_argument(key, type=lambda p: Path(p).resolve())
    parser.add_argument('--jobs', type=int, default=1)
    args = parser.parse_args()
    start = datetime.now(timezone.utc).isoformat()
    frozen = oracle.inventory()
    check_source(args.source)
    args.out.mkdir(mode=0o700)
    folder = args.out / 'cases'
    folder.mkdir()
    prepare(args.source, args.out)
    build_capture(args.source, args.build, args.out)
    binary = args.out / 'capture'
    before = identity(args.source, args.build, args.out, args.vi)
    oracle.check_suites(binary, frozen['rdp'])
    oracle.check_suites(args.vi, frozen['vi'])
    results = capture_all(binary, folder, frozen['cases'], args.jobs)
    receipt = dict(start=start, end=datetime.now(timezone.utc).isoformat(), identity=before, results=results)
    (args.out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    report = oracle.inspect(folder, args.archive)
    (args.out / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    if before != identity(args.source, args.build, args.out, args.vi):
        raise SystemExit('renderer identity changed')
    if any(r.get('exit_code') != 0 for r in results.values()) or report != oracle.load_manifest():
        raise SystemExit('oracle regeneration failed')


if __name__ == '__main__':
    main()
