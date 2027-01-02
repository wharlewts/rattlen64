#!/usr/bin/env bash
# Keep generated files outside the checkout. Use a new output directory.
set -euo pipefail
out=$(realpath -m "$1")
cd "$(dirname "$0")"
mkdir "$out"
root=$(git rev-parse --show-toplevel)
git rev-parse HEAD >"$out/revision"
sha256sum Rattle.json src/lib.rt proofs/Lib.antt runner/{Rattle.json,src/main.rt} \
    verify.sh check.py >"$out/helper.sha256"
(
    cd runner
    cargo-rattle prove --offline --no-cache --target-dir "$out/target"
) 2>&1 | tee "$out/prove.log"
bin="$out/target/prove/bin/pak_enumerate"
sha256sum "$bin" >"$out/binary.sha256"
"$bin" >"$out/words.csv"
python3 -B check.py "$out/words.csv" | tee "$out/summary.json"

# Mutate the checked decision in isolation, leaving both contracts intact.
m="$out/negative"
mkdir -p "$m"/{tools/pak_address,crates/pif}
cp -R Rattle.json src proofs runner "$m/tools/pak_address/"
cp -R "$root"/crates/pif/{Rattle.json,src,specs,proofs} "$m/crates/pif/"
cd "$m/tools/pak_address/runner"
sed -i 's/word \& 31/word \& 15/' ../src/lib.rt
cargo-rattle build --offline --target-dir "$m/target" --release >"$m/build.log" 2>&1
"$m/target/release/pak_enumerate" >"$m/words.csv"
if python3 -B "$root/tools/pak_address/check.py" "$m/words.csv" >"$m/check.log" 2>&1; then
    echo "ERROR: mutation survived enumeration" >&2
    exit 1
fi
grep 'ValueError: word 0x0010:' "$m/check.log"
if cargo-rattle prove --offline --no-cache --target-dir "$m/target" >"$m/prove.log" 2>&1; then
    echo "ERROR: mutation proved" >&2
    exit 1
fi
grep 'valid_address' "$m/prove.log"
