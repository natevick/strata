#!/usr/bin/env python3
import argparse, concurrent.futures as cf, os, random, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STRATA = os.path.join(HERE, "..", "strata")
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
WHO = ["-c", "user.name=T", "-c", "user.email=t@example.com"]
WORDS = ["alpha", "beta", "gamma", "aaaa", "aa", "}", "", "  end", "x = 1", "Needle", "needle", "\u00e9t\u00e9", "\ttab", "a\rb", "ZeBra"]


def git(repo, *args, env=None):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, env={**ENV, **(env or {})})
    if p.returncode:
        raise RuntimeError(f"git {args}: {p.stderr.decode()}")
    return p.stdout


class Awkward:
    def __init__(self, path, seed):
        self.path = path
        self.rng = random.Random(seed)
        self.clock = 1_500_000_000
        self.made = 0
        git(".", "init", "-q", "-b", "main", path)

    def when(self):
        t = f"{self.clock} +0000"
        return {"GIT_AUTHOR_DATE": t, "GIT_COMMITTER_DATE": t}

    def commit(self):
        self.clock += self.rng.choice([0, 0, 1, 50, -500, 1000])
        self.made += 1
        git(self.path, "add", "-A")
        git(self.path, *WHO, "commit", "-q", "--allow-empty", "-m", f"c{self.made}", env=self.when())

    def text(self):
        end = self.rng.choice(["\n", "\n", "\r\n"])
        body = end.join(self.rng.choice(WORDS) for _ in range(self.rng.randrange(0, 40)))
        tail = self.rng.choice([b"", b"", b"", b"\0bin\xff\n"])
        return (body + self.rng.choice(["", end])).encode() + tail

    def files(self):
        out = []
        for d, ds, fs in os.walk(self.path):
            if ".git" in ds:
                ds.remove(".git")
            out += [os.path.join(d, f) for f in fs]
        return sorted(out)

    def write_file(self, have):
        folders = self.rng.sample(["a", "b", "a.b", "a-b", "deep/er"], self.rng.randrange(0, 3))
        d = os.path.join(self.path, *folders)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, self.rng.choice(["f", "g", "a", "b", "f.txt", "index.js"]))
        if os.path.islink(p):
            os.unlink(p)
        with open(p, "wb") as f:
            f.write(self.text())

    def edit_file(self, have):
        p = self.rng.choice(have)
        if os.path.islink(p):
            return
        with open(p, "rb") as f:
            lines = f.read().split(b"\n")
        lines.insert(self.rng.randrange(len(lines) + 1), self.rng.choice(WORDS).encode())
        if len(lines) > 3 and self.rng.random() < 0.5:
            lines.pop(self.rng.randrange(len(lines)))
        with open(p, "wb") as f:
            f.write(b"\n".join(lines))

    def move_file(self, have):
        p = self.rng.choice(have)
        folder = self.rng.choice(["moved", "a", "z"]) + str(self.rng.randrange(5))
        name = os.path.basename(p) if self.rng.random() < 0.6 else f"new{self.rng.randrange(9)}"
        to = os.path.join(self.path, folder, name)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        os.rename(p, to)

    def delete_file(self, have):
        os.unlink(self.rng.choice(have))

    def change_mode(self, have):
        p = self.rng.choice(have)
        if not os.path.islink(p):
            os.chmod(p, self.rng.choice([0o644, 0o755]))

    def link_file(self, have):
        p = os.path.join(self.path, f"link{self.rng.randrange(3)}")
        if os.path.lexists(p):
            os.unlink(p)
        os.symlink(self.rng.choice(["needle", "alpha", "a/f"]), p)

    def put(self, folder, name, lines):
        d = os.path.join(self.path, folder)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, name), "w") as f:
            f.write("\n".join(lines))

    def rival_renames(self):
        tag = self.rng.randrange(10**6)
        lines = ["marker"] + [f"needle {tag} line {i} alpha" for i in range(40)]
        self.put(f"old{tag}", "f", lines)
        self.commit()
        shutil.rmtree(os.path.join(self.path, f"old{tag}"))
        for folder, name, start in (("same", "f", 1), ("other", "g", 0)):
            kept = self.rng.randrange(22, 40)
            self.put(f"{folder}{tag}", name, lines[start:kept] + [f"new {i} text beta gamma, not there" for i in range(40 - kept)])
        self.commit()

    def crowd_of_renames(self):
        tag = self.rng.randrange(10**6)
        many = 7
        shared = [f"shared {tag} line {i} beta gamma" for i in range(40)]
        olds = []
        for k in range(many):
            olds.append([f"crowd{k}!"] + shared + [f"own {tag} {k} {i} alpha" for i in range(self.rng.randrange(5, 25))])
            self.put(f"crowd{tag}", f"old{k}", olds[k])
        self.commit()
        shutil.rmtree(os.path.join(self.path, f"crowd{tag}"))
        for k in range(many):
            source = olds[self.rng.randrange(3)]
            kept = self.rng.randrange(30, len(source))
            self.put(f"moved{tag}", f"new{k}", source[:kept])
        self.commit()

    def step(self):
        moves = [self.write_file] * 3 + [self.edit_file] * 3 + [self.move_file, self.delete_file, self.change_mode, self.link_file]
        for _ in range(self.rng.randrange(1, 5)):
            have = self.files()
            act = self.rng.choice(moves) if have else self.write_file
            try:
                act(have)
            except OSError:
                pass
        self.commit()

    def branch_and_merge(self, i):
        main_line = int(git(self.path, "rev-list", "--count", "--first-parent", "HEAD"))
        back = f"HEAD~{self.rng.randrange(1, 4)}" if main_line > 5 else "HEAD"
        git(self.path, "checkout", "-q", "-B", f"side{i}", back)
        self.step()
        self.step()
        git(self.path, "checkout", "-q", "main")
        self.step()
        git(self.path, *WHO, "merge", "-q", "-s", "ours", "-m", "merge", f"side{i}", env=self.when())

    def submodule(self):
        sha = "%040x" % self.rng.getrandbits(160)
        os.makedirs(os.path.join(self.path, "sub"), exist_ok=True)
        git(self.path, "update-index", "--add", "--cacheinfo", f"160000,{sha},sub")
        git(self.path, *WHO, "commit", "-q", "-m", "sub", env=self.when())

    def build(self, steps=120):
        self.step()
        for i in range(steps):
            r = self.rng.random()
            if r < 0.12 and i > 5:
                self.branch_and_merge(i)
            elif r < 0.18:
                self.submodule()
            elif r < 0.26:
                self.rng.choice([self.rival_renames, self.crowd_of_renames])()
            else:
                self.step()
            if i == steps // 2:
                git(self.path, "repack", "-adq", "--depth=50")
            if i == steps * 3 // 4:
                make_index(self.path, self.path + ".stale")
        return self.path


def make_index(repo, index):
    subprocess.run([STRATA, "index", "-q", "-C", repo, "--index", index], check=True)


def needles(repo, rng, many):
    listing = git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype)")
    blobs = [l.split()[0].decode() for l in listing.split(b"\n") if l.endswith(b"blob")]
    out = [(b"Subproject commit ", False), (b"project commit 1", False), (b"needle", True), (b"zebra", True), (b"marker", False)] + [(b"crowd%d!" % k, False) for k in range(7)]
    while len(out) < many:
        d = git(repo, "cat-file", "blob", rng.choice(blobs))
        if len(d) < 4:
            continue
        shape = rng.random()
        size = rng.randrange(1, 3) if shape < 0.05 else rng.randrange(3, 30) if shape < 0.75 else rng.randrange(30, 90)
        at = rng.randrange(len(d))
        cut = d[at:at + size]
        if shape > 0.12:
            cut = max(cut.split(b"\n"), key=len)
        if b"\0" in cut or not cut:
            continue
        try:
            cut.decode()
        except UnicodeDecodeError:
            continue
        out.append((cut, rng.random() < 0.15 and cut.isascii()))
    return out


def ask(repo, needle, fold, index, rev):
    flag = ["-i"] if fold else []
    want = git(repo, "log", *flag, b"-S" + needle, "--format=%H", rev)
    p = subprocess.run([STRATA, "find", "-q", "-C", repo, "--index", index, "--format", "hash", *flag, "--", needle, rev], capture_output=True)
    return want, p.stdout, p.stderr


def main():
    a = argparse.ArgumentParser(description="Ask git and strata the same random questions and compare the answers byte for byte.")
    a.add_argument("--seed", type=int, default=1)
    a.add_argument("--each", type=int, default=100)
    a.add_argument("--jobs", type=int, default=20)
    a.add_argument("--synthetic", type=int, default=4)
    a.add_argument("--keep", help="copy repositories that gave a different answer here")
    a.add_argument("repos", nargs="*")
    o = a.parse_args()
    bad = total = hits = 0
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "/var/tmp")) as tmp, cf.ThreadPoolExecutor(o.jobs) as pool:
        make = lambda k: Awkward(os.path.join(tmp, f"r{k}"), o.seed * 1000 + k).build()
        repos = o.repos or list(pool.map(make, range(o.synthetic)))
        jobs = []
        for k, repo in enumerate(repos):
            index = os.path.join(tmp, f"i{k}")
            make_index(repo, index)
            rng = random.Random(o.seed * 7919 + k)
            branches = git(repo, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/tags").decode().split()
            for needle, fold in needles(repo, rng, o.each):
                stale = repo + ".stale"
                pick = stale if os.path.exists(stale) and rng.random() < 0.5 else index
                rev = rng.choice(branches) if branches and rng.random() < 0.3 else "HEAD"
                jobs.append((repo, needle, fold, pool.submit(ask, repo, needle, fold, pick, rev)))
        for repo, needle, fold, f in jobs:
            want, got, err = f.result()
            total += 1
            hits += want.count(b"\n")
            if want == got and not err:
                continue
            bad += 1
            w, g = set(want.split()), set(got.split())
            if bad <= 8:
                print(f"DIFFERENT {repo} {needle!r} fold={fold}: git {len(w)}, strata {len(g)}, missing {sorted(w - g)[:2]}, extra {sorted(g - w)[:2]} {err[:200]!r}")
                if o.keep:
                    shutil.copytree(repo, os.path.join(o.keep, f"bad{bad}"), dirs_exist_ok=True, symlinks=True)
    print(f"{total} questions, {hits} commits in the answers, {bad} different")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
