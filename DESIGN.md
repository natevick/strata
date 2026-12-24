# Design

## The fact it rests on

Take two versions of a file and pair up some of their lines, equal and in the same order. A text with no line break that sits wholly in paired lines occurs equally often in both versions. So if a commit changes how often a text occurs, the text occurs in some unpaired line.

The index therefore needs only the unpaired lines of each change. Pairing fewer lines than possible costs time later, never an answer, so the line differ in `lines.blood` is fast and simple: trim both ends, pair lines that occur once on each side, take the longest rising run, and grow each pair outwards.

Lines are compared by a 64-bit hash. A collision could hide a change.

## The index

A document is up to four changed files of one commit. Each byte falls into one of 64 classes: letters without case, digits, common punctuation, and a few for the rest. Three classes make an 18-bit gram. For each gram, a block lists the documents whose changed lines have it, as Rice-coded gaps.

Classes make the dictionary small. Plain trigrams gave 39 million dictionary entries on Rails, mostly from binaries and minified scripts, and an index bigger than the repository.

A block also keeps the first eight bytes of the object ids on both sides of each file, so checking a document needs no tree walk. If eight bytes fit more than one object, the commit is checked in full.

The commit graph is stored in `git log` order, so results need no sorting when the question starts from the indexed tip.

## A question

1. Look up the text's grams in each block and intersect the lists.
2. Read the files of each remaining document and count the text in both versions.
3. For a commit where a count differs, diff its trees again. If files were both added and deleted, run rename detection and count across each rename.
4. Print in log order.

## Matching git

- `rename.blood` follows `diffcore-rename.c` and `diffcore-delta.c`: exact matches, then unique names at 75%, then a matrix with four candidates per file, limited to 1000 × 1000.
- Rename detection runs only when it could change the answer. A rename can only cancel an added file against a deleted one with the same count.
- Merges are skipped, as `git log` does by default.
- Commits come out by date, and equal dates keep the order they were found in.

## Reading packs

`store.blood` maps each pack once. Every thread has its own inflater and cache. Only finished objects are cached: keeping the steps of each delta chain touched gigabytes to answer one question about the kernel.
