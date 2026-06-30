# The nonce partition, and why bits 6,7 = 0

## Proof-of-work in one line
A Bitcoin miner varies the 80-byte block header's 32-bit `nonce` until
`SHA256(SHA256(header))` (read big-endian / "displayed" reversed) is below the
difficulty target.

## Parallelising the search
To use many CPUs/threads you must split the nonce space so no two workers test
the same nonce. The cheapest, fastest split is **byte-strided interleaving**:

```
worker L  searches nonces  L, L+256, L+512, L+768, ...   (stride 256)
```

Equivalently: **the low byte of the nonce IS the worker id**, and the per-worker
counter occupies the upper three bytes:

```
nonce = (counter << 8) | worker_id            worker_id in [0, n_workers)
```

This needs no shared state and no coordination — each worker just walks its own
residue class mod 256. It is the natural way to make the single-threaded
reference loop (`nonce++`) use N cores.

## Why ≤64 workers ⇒ header bits 6,7 = 0
A byte has 256 values, but with `n_workers = 64` only residues `0..63` are ever
assigned to a worker. Residues `64..255` are **never searched**, so no winning
nonce can have a low byte ≥ 64. Therefore:

```
low byte in [0,63]   <=>   bits 6 (0x40) and 7 (0x80) of the nonce are 0
```

The bit-6/7 "gap" is not a deliberate reservation — it is the **unused top two
bits of a one-byte, 64-entry worker-id field.** Consequences, all checkable:

- all 64 low-byte values 0..63 occur (every worker wins sometimes);
- bits 0..5 are ~uniform (which of 64 workers won is ~random);
- bits 8..31 (the counter) are unconstrained;
- the worker-id (low 6 bits) is statistically independent of the counter.

## Tuning the worker count
- `n_workers = 32` ⇒ low byte in [0,31] ⇒ bits **5,6,7** all 0.
- `n_workers = 64` ⇒ low byte in [0,63] ⇒ bits **6,7** 0  (the early-chain case).
- `n_workers = 128` ⇒ low byte in [0,127] ⇒ only bit **7** 0.
- `n_workers = 256` ⇒ full byte used ⇒ no gap (looks like an ordinary miner).

Run `./early_miner 32` vs `./early_miner 64` vs `./early_miner 128` to see the
gap move.

## Note on stride
Using stride 256 (a whole byte) with only 64 workers wastes 3/4 of each
byte-residue cycle, but it makes the worker index a trivial byte write. A tight
stride of `n_workers` would cover every nonce and leave no gap — so the gap is a
direct artefact of the byte-aligned indexing choice.
