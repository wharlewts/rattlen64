# Tracked source check

Run from the repository root after staging changes or on a named revision.

```sh
python3 -B tools/source_policy/check.py
python3 -B tools/source_policy/check.py --tree HEAD
python3 -B -m unittest discover -s tools/source_policy
```

The default reads all staged Git blobs, including unchanged tracked files.
Untracked files and unstaged edits stay outside the check. Use `--tree` with
a local commit, branch, tag or tree ID to inspect one snapshot. An exit
status of 0 means the scan passed, 1 indicates rejected paths, and 2
indicates a command or input error. The script reads local objects without
checking out files, unpacking archives or uploading content.

The scan rejects common cartridge, save, input movie, binary, archive and
media extensions. It checks for cartridge signatures in four byte orders,
known container signatures, binary control characters, invalid UTF-8 and
external large-file pointers. It rejects symlinks, submodules and unresolved
index entries. The sole binary exception is the repository logo at its
reviewed path and SHA-256 digest. Text SVG charts are source files. The
scanner rejects embedded base64 image data URLs.

This is a screening check. It cannot identify every encoded payload,
determine ownership, or detect arbitrary copyrighted text. Review staged
changes separately. A passing snapshot says nothing about earlier history,
other refs or local untracked data.
