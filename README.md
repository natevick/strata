# strata

When did this line enter the codebase, and when did it leave?

`git log -S` answers that by unpacking both versions of every file ever changed, on one core, every time you ask. strata reads the history once, keeps an index of the lines that changed, and answers in milliseconds. It gives the same commits in the same order.

Written in [Blood](https://blood-lang.org/) with no dependencies beyond its standard library.

```
$ strata find has_secure_token -n 2 --lines
a2c51def1e  2025-10-02  Add prefix option to has_secure_token for improved token identification  Ben Garcia
    5 → 6  activerecord/lib/active_record/secure_token.rb
    ...
```

## Speed

**Linux**, 1,531,069 commits. The index took 47.2 s to build and is 673 MB.

| Text | Commits found | `git log -S` | git, all threads | strata |
|---|--:|--:|--:|--:|
| `kmem_cache_create_usercopy` | 54 | 7 min 36 s | 1 min 10 s | 25 ms |
| `io_uring_register` | 54 | not run | 1 min 8 s | 257 ms |
| `spin_lock_irqsave(&` | 14,084 | not run | 1 min 8 s | 1.3 s |

**Rails**, 102,818 commits. The index took 2.5 s to build and is 79 MB.

| Text | Commits found | `git log -S` | git, all threads | strata |
|---|--:|--:|--:|--:|
| `has_secure_token` | 23 | 7.0 s | 1.9 s | 35 ms |
| `ActiveRecord::Base` | 3,830 | 7.1 s | 1.9 s | 304 ms |
| `def initialize(` | 2,075 | 7.0 s | 1.9 s | 146 ms |
| `# frozen_string_literal: true` | 1,075 | 6.9 s | 1.9 s | 126 ms |

`git, all threads` splits the commits across 32 `git diff-tree` processes. Medians of five runs for strata and one run each for git, on a 16-core Ryzen 9 5900XT with files already in memory. `tools/bench.py` repeats this and checks that the answers agree.

## Use

```
strata find TEXT [REV]     newest first; see `strata help` for the options
strata index               build the index now instead of on the first question
strata check               rebuild every object and compare its hash with its name
strata mcp                 serve coding agents over MCP
```

The index goes in `.git/strata/index`. Use `--index FILE` to keep it elsewhere. Commits made after the index was built are read directly. When there are more than 500 of them, or 1% of the history if that is more, the index is built again.

For an agent, run `strata mcp` as a stdio server. It has one read-only tool, `text_history`.

## Build

```
docker build -t blood-toy toolchain
./b blood build . --release -o strata
```

`./b` runs a command in that container. The binary needs only glibc. `toolchain/install.sh` is Blood's own installer, under the license beside it.

## How it is checked

`tools/conform.py` cuts random texts out of a repository's history, asks git and strata the same question, and compares the lists of commits byte for byte. With no arguments it builds repositories full of awkward history: competing renames, submodules, symlinks, skewed clocks, merges, mode changes, CRLF, and folders that become files.

`./b blood test` runs the unit and property tests.

The comparison was itself tested by breaking strata on purpose. It caught every break tried but one: weighing one candidate per file instead of four when many files are renamed at once.

## Limits

- Exact text only. No regular expressions and no `-G`.
- Texts under three bytes, or with a line break, can't use the index, so every change is read.
- Git's default settings are assumed. `diff.renames`, `diff.renameLimit`, `textconv` filters, `.gitattributes` and `refs/replace` are ignored.
- `--in PATH` filters the answer. Git's own path limits also simplify history, so they can give a different list.
- Partial clones, SHA-256 repositories and reftable aren't supported.
- Loose objects are all read at the start of every question. Run `git gc` if there are many.
- Built and tested on x86-64 Linux only.

[DESIGN.md](DESIGN.md) explains how it works.

## License

[MIT](LICENSE)
