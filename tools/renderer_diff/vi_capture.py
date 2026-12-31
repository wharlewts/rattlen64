"""Capture one VI prefix from the pinned upstream suite using Mesa lavapipe."""

import argparse
import hashlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

from hidden_capture import check_source
from upstream_fill import HERE, git, replace_once
from vi_oracle import inventory, fingerprint, validate, check_request


def prepare(source, out):
    # Keep all MT draws including the reference-only hidden capacity.
    utils = git(source, 'show', 'HEAD:conformance_utils.hpp')
    token = 'v &= 0x03030303u;\n\t\trdram_reference[i] = v;\n\t\trdram_gpu[i] = v;'
    utils = replace_once(utils, token, token.replace('rdram_gpu[i]', 'if (i < gpu.get_hidden_rdram_size() / 4) rdram_gpu[i]'))
    (out / 'vi_utils.hpp').write_text(utils)
    code = git(source, 'show', 'HEAD:vi_conformance.cpp')
    code = replace_once(code, '#include "conformance_utils.hpp"', '#include "vi_utils.hpp"\n#include "vi_export.hpp"')
    code = replace_once(code, 'if (!state.init())', """
        trace.open("events.txt");
        if (!trace || !std::getenv("VK_DRIVER_FILES") || !std::getenv("VK_ICD_FILENAMES"))
            return EXIT_FAILURE;
        if (!state.init())""")
    for receiver, wrapper in [('state.', 'VIRecorder{state}.'), ('state.combined->', 'VIRecorder{*state.combined}.'),
                              ('gpu.', 'VIRecorder{gpu}.')]:
        code = code.replace(receiver + 'set_vi_register', wrapper + 'set_vi_register')
    code = replace_once(code, 'gpu.set_crop_rect(', 'VIRecorder{gpu}.set_crop_rect(')
    code = replace_once(code, 'state.end_frame();', 'trace << "reset\\n"; state.end_frame();')
    code = replace_once(code, 'state.combined->end_frame();', 'vi_frame(state, i);')
    code = replace_once(code, 'gpu.end_frame();', '''
    trace << "field 0\\n";
    vi_input("0.parallel", gpu);
    auto before = state.iface.frame_count_for_context[0];
    gpu.end_frame();
    if (state.iface.frame_count_for_context[0] != before + 1)
        throw std::runtime_error("missing or extra scanline result");
    vi_image("0.analytic", reference_result, ref_width, ref_height);
    vi_image("0.parallel", state.iface.scanout_result[0], state.iface.widths[0], state.iface.heights[0]);''')
    (out / 'vi.cpp').write_text(code)
    (out / 'vi_export.hpp').write_bytes((HERE / 'vi_export.hpp').read_bytes())
    return {name: hashlib.sha256(git(source, 'show', 'HEAD:' + name).encode()).hexdigest()
            for name in ('vi_conformance.cpp', 'conformance_utils.hpp')}


def compile_adapter(source, build, out, env):
    lines = subprocess.check_output(['ninja', '-t', 'commands', 'vi-conformance'],
                                    cwd=build, env=env, text=True).splitlines()
    cpp = str(source / 'vi_conformance.cpp')
    compile_cmd, = [shlex.split(line) for line in lines if line.endswith(cpp)]
    link = shlex.split(lines[-1])
    if link[:2] != [':', '&&'] or link[-2:] != ['&&', ':']:
        raise ValueError('unexpected linker command')
    # Resolve static archives against the shared build. Both commands run privately.
    obj = compile_cmd[compile_cmd.index('-o') + 1]
    compile_cmd.insert(1, '-I' + str(source))
    commands = []
    libraries = {}
    for argv in (compile_cmd, link[2:-2]):
        args = []
        for arg in argv:
            arg = arg.replace(obj, 'vi.o').replace(cpp, 'vi.cpp')
            arg = arg.replace('CMakeFiles/vi-conformance.dir/link.d', 'link.d')
            if arg.endswith('.a'):
                libraries[arg] = fingerprint(build / arg)
                arg = str(build / arg)
            args.append(arg)
        commands.append(shlex.join(args))
        (out / 'commands.log').write_text('\n'.join(commands) + '\n')
        subprocess.run(args, cwd=out, env=env, check=True)
    return libraries


def private_env(out, library):
    if library.name != 'libvulkan_lvp.so' or not library.is_file():
        raise ValueError('supply an installed Mesa lavapipe library')
    descriptor = out / 'lvp.json'
    descriptor.write_text(json.dumps(dict(file_format_version='1.0.0',
                                         ICD=dict(library_path=str(library), api_version='1.3.0'))))
    cache = out / 'cache'
    cache.mkdir()
    return dict(PATH=os.environ['PATH'], HOME=str(out), TMPDIR=str(out), XDG_CACHE_HOME=str(cache),
                GRANITE_DEFAULT_CACHE_DIRECTORY=str(cache), MESA_SHADER_CACHE_DISABLE='true',
                LP_NUM_THREADS='2', VK_DRIVER_FILES=str(descriptor), VK_ICD_FILENAMES=str(descriptor),
                VK_LOADER_LAYERS_DISABLE='~implicit~')


def capture(out, env, suite, fields):
    binary = out / 'vi-conformance'
    listing = subprocess.check_output([binary, '--list-suites'], cwd=out, stderr=subprocess.STDOUT, env=env)
    if listing.splitlines() != [b'[INFO]: Suite: ' + name.encode() for name in inventory()['vi']]:
        raise ValueError('VI suite inventory changed')
    (out / 'suites.log').write_bytes(listing)
    folder = out / 'fields'
    folder.mkdir()
    args = [str(binary), '--suite', suite, '--range', '0', str(fields - 1)]
    with (out / 'capture.log').open('wb') as log:
        subprocess.run(args, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT,
                       timeout=180 + fields * 30, check=True)
    return args


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'build', 'out', 'lavapipe'):
        parser.add_argument('--' + key, type=lambda s: Path(s).resolve(), required=True)
    parser.add_argument('--suite', choices=inventory()['vi'], required=True)
    parser.add_argument('--fields', type=int, required=True)
    args = parser.parse_args()
    check_request(args.suite, args.fields)
    if sys.byteorder != 'little':
        raise ValueError('requires little-endian host memory')
    os.environ['GIT_OPTIONAL_LOCKS'] = '0'
    check_source(args.source)
    out = args.out
    out.mkdir(mode=0o700)
    env = private_env(out, args.lavapipe)
    inputs = prepare(args.source, out)
    libraries = compile_adapter(args.source, args.build, out, env)
    command = capture(out, env, args.suite, args.fields)
    result = validate(out, args.suite, args.fields)
    result.update(upstream=inputs, libraries=libraries, command=command, driver=fingerprint(args.lavapipe),
                  utc=datetime.now(timezone.utc).isoformat())
    receipt = out / 'receipt.json'
    receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print('receipt sha256', fingerprint(receipt))
    print(result['reference'], json.dumps(result['fields']))


if __name__ == '__main__':
    main()
