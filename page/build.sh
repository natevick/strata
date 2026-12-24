#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
repo=${1:?usage: page/build.sh SINATRA_BARE_REPO}
mkdir -p dist
./b blood build strata.strata_call --target wasm32-unknown-unknown --emit cdylib --opt 3 -o strata.wasm
cp strata.wasm dist/strata.wasm
cp "$repo"/objects/pack/pack-*.idx dist/sinatra-idx.bin
cp "$repo"/objects/pack/pack-*.pack dist/sinatra-pack.bin
chmod u+w dist/*
BLOOD_THREADS=1 ./strata index -q -C "$repo" --index "$PWD/dist/sinatra-strata.bin"
python3 -I - "$repo" <<'P'
import json, os, subprocess, sys
tip = subprocess.check_output(["git", "-C", sys.argv[1], "rev-parse", "HEAD"], text=True).strip()
linux = json.load(open("bench/linux.json"))
row = linux["rows"][0]
race = [["git log -S", row["git_s"], ""], ["git, split across 32 threads", row["git_all_cores_s"], ""], ["strata, with its index", round(row["strata_s"], 3), "s"]]
size = sum(os.path.getsize("dist/" + n) for n in ("strata.wasm", "sinatra-idx.bin", "sinatra-pack.bin", "sinatra-strata.bin"))
page = open("page/index.html").read()
for key, value in {"TIP": tip, "RACE": json.dumps(race), "KHITS": str(row["commits"]), "BHITS": f"{linux['rows'][2]['commits']:,}", "BTIME": f"{linux['rows'][2]['strata_s']:.1f}", "KBUILD": str(round(linux["index_s"])), "KSIZE": str(round(linux["index_bytes"] / 1e6)), "TOTAL": f"{size / 1e6:.1f}"}.items():
    assert f"__{key}__" in page, key
    page = page.replace(f"__{key}__", value)
open("dist/index.html", "w").write(page)
P
ls -la dist
