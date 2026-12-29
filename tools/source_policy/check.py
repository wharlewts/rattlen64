"""Audit local Git blobs for binary media and emulator artifacts."""
import argparse
import codecs
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys

LOGO = b'assets/rattlen64-logo.png'
LOGO_SHA = '964d33dd402d0f7ad2b76ecf65d416898e97d882c120f13a7ebd1598cb91669c'
FORBIDDEN = re.compile(
    rb'\.(?:z64|v64|n64|u64|ndd|d64|64dd|rom|bin|iso|img|elf|exe|dll|so|o|a|wasm|'
    rb'sav|save|state|savestate|sra|srm|sram|eeprom|eep|fla|flash|flashram|mpk|pak|'
    rb'm64|m64p|n64s|m64pstate|pj|st|ss|bk2|fm2|tas|'
    rb'zip|7z|rar|tar|gz|gzip|tgz|bz2|tbz2?|xz|txz|lz|lzma|zst|tzst|cab|jar|'
    rb'png|jpg|jpeg|gif|webp|bmp|tiff?|avif|ico|mp4|webm|avi|mov|mkv|wav|mp3|flac)'
    rb'[0-9]*(?:\.|$)', re.I)
ROM = re.compile(b'|'.join(bytes.fromhex(x) for x in ('80371240', '37804012', '40123780', '12408037')))
CONTROL = re.compile(rb'[\x00-\x08\x0b\x0e-\x1f\x7f]')
MAGIC = (b'M64\x1a', b'M64+SAVE', b'N64S', b'PK\x03\x04', b'!<arch>\n', b'GIF87a', b'GIF89a',
         b'version https://git-lfs.github.com/spec/v1')
EMBED = re.compile(rb'data:(?:image/[^;,]+|application/octet-stream);base64,', re.I)


def git(root, *args):
    return ['git', '--no-replace-objects', '-C', str(root), *args]


def entries(root, tree):
    if tree is None:
        args = ('ls-files', '--cached', '--stage', '-z')
    else:
        oid = subprocess.check_output(git(root, 'rev-parse', '--verify', '--end-of-options',
                                          tree+'^{tree}')).strip().decode('ascii')
        args = ('ls-tree', '-rz', '--full-tree', oid)
    for entry in subprocess.check_output(git(root, *args)).split(b'\0'):
        if not entry:
            continue
        meta, path = entry.split(b'\t', 1)
        mode, middle, last = meta.split()
        if tree is None and last != b'0':
            yield path, None
        else:
            yield path, (middle if tree is None else last) if mode in (b'100644', b'100755') else None


def inspect_blob(stream, size, logo):
    """Consume the whole blob even when it fails. Bound memory for large objects."""
    decoder = codecs.getincrementaldecoder('utf-8')()
    digest = sha256()
    reason, tail = None, b''
    remaining = size
    while remaining:
        chunk = stream.read(min(65536, remaining))
        if not chunk:
            raise ValueError('truncated Git blob')
        first = remaining == size
        remaining -= len(chunk)
        if logo:
            digest.update(chunk)
        elif not reason:
            window = tail + chunk
            if ROM.search(window):
                reason = 'cartridge header'
            elif first and (chunk.startswith(MAGIC) or chunk[257:262] == b'ustar'):
                reason = 'save, movie, archive, image or external pointer'
            elif CONTROL.search(chunk) or EMBED.search(window):
                reason = 'binary data or embedded media'
            else:
                try:
                    decoder.decode(chunk, final=not remaining)
                except UnicodeDecodeError:
                    reason = 'invalid UTF-8'
            tail = chunk[-128:]
    if logo and digest.hexdigest() != LOGO_SHA:
        return 'unrecognized logo content'
    return reason


def check(root, tree=None):
    failures = []
    count = 0
    with subprocess.Popen(git(root, 'cat-file', '--batch'), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as batch:
        for path, oid in entries(root, tree):
            count += 1
            if oid is None:
                reason = 'nonregular file or unresolved index'
            elif path != LOGO and FORBIDDEN.search(path.rsplit(b'/', 1)[-1].rstrip(b' .')):
                reason = 'forbidden file extension'
            else:
                batch.stdin.write(oid+b'\n')
                batch.stdin.flush()
                header = batch.stdout.readline().split()
                if len(header) != 3 or header[:2] != [oid, b'blob']:
                    raise ValueError('missing or unexpected Git object')
                reason = inspect_blob(batch.stdout, int(header[2]), path == LOGO)
                if batch.stdout.read(1) != b'\n':
                    raise ValueError('bad Git batch framing')
            if reason:
                failures.append((os.fsdecode(path), reason))
    if batch.returncode:
        raise ValueError('Git object reader failed')
    return count, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tree', help='audit a named tree instead of the staged index')
    args = parser.parse_args()
    os.environ['GIT_NO_LAZY_FETCH'] = '1'
    try:
        count, failures = check(Path(__file__).resolve().parents[2], args.tree)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    for path, reason in failures:
        print(f'{path!r} — {reason}', file=sys.stderr)
    print(f'Checked {count} entries, rejected {len(failures)}.')
    return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main())
