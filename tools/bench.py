#!/usr/bin/env python3
import argparse, concurrent.futures as cf, json, os, statistics, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
STRATA = os.path.join(HERE, "..", "strata")
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}


def timed(*cmd):
    t = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, env=ENV)
    took = time.perf_counter() - t
    if p.returncode:
        sys.exit(p.stderr.decode())
    return took, p.stdout


def git_on_every_core(repo, needle, cores):
    t = time.perf_counter()
    commits = subprocess.run(["git", "-C", repo, "rev-list", "--no-merges", "HEAD"], capture_output=True, env=ENV).stdout.split()
    size = 256
    chunks = [b"\n".join(commits[i:i + size]) + b"\n" for i in range(0, len(commits), size)]
    cmd = ["git", "-C", repo, "diff-tree", "--stdin", "-r", "-M", "--root", "-S" + needle, "--name-only"]
    with cf.ThreadPoolExecutor(cores) as pool:
        out = list(pool.map(lambda c: subprocess.run(cmd, input=c, capture_output=True, env=ENV).stdout, chunks))
    took = time.perf_counter() - t
    known = set(commits)
    return took, [l for o in out for l in o.split(b"\n") if l in known]


def main():
    a = argparse.ArgumentParser(description="Time strata against git, and check that they agree.")
    a.add_argument("--runs", type=int, default=5)
    a.add_argument("--no-plain-git", action="store_true", help="skip the slow single command")
    a.add_argument("--out")
    a.add_argument("repo")
    a.add_argument("needles", nargs="+")
    o = a.parse_args()
    rows = []
    with tempfile.TemporaryDirectory(dir="/var/tmp") as tmp:
        index = os.path.join(tmp, "index")
        built, _ = timed(STRATA, "index", "-q", "-C", o.repo, "--index", index)
        size = os.path.getsize(index)
        print(f"{o.repo}: index built in {built:.2f} s, {size / 1e6:.0f} MB")
        for needle in o.needles:
            runs = [timed(STRATA, "find", "-q", "-C", o.repo, "--index", index, "--format", "hash", "--", needle) for _ in range(o.runs)]
            mine = statistics.median(r[0] for r in runs)
            wide, wide_hits = git_on_every_core(o.repo, needle, os.cpu_count())
            row = {"needle": needle, "commits": runs[0][1].count(b"\n"), "strata_s": round(mine, 4), "git_all_cores_s": round(wide, 2)}
            row["same_as_all_cores"] = set(runs[0][1].split()) == set(wide_hits)
            if not o.no_plain_git:
                plain, want = timed("git", "-C", o.repo, "log", "-S" + needle, "--format=%H", "HEAD")
                row["git_s"] = round(plain, 2)
                row["identical"] = want == runs[0][1]
            rows.append(row)
            print(json.dumps(row), flush=True)
    if o.out:
        with open(o.out, "w") as f:
            json.dump({"repo": os.path.basename(o.repo), "index_s": round(built, 2), "index_bytes": size, "rows": rows}, f, indent=1)


if __name__ == "__main__":
    main()
