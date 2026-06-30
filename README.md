# Early Distributed Miner (EDM)

A small, standalone reconstruction of an **early-Bitcoin parallel/distributed CPU
miner** — the mining architecture that produced the dominant nonce structure
visible in 2009–2010 blocks.

It is an *educational / historical* artifact: it demonstrates how partitioning
the proof-of-work nonce search across many parallel workers leaves a specific,
measurable fingerprint in the block header's nonce. **No identity attribution is
made or implied.**

## The idea in one paragraph

Bitcoin proof-of-work searches the 32-bit header `nonce` for a value whose
double-SHA-256 hash is below target. To use many CPUs/threads, you must
**partition the nonce space** so workers never duplicate work. The simplest,
fastest partition is **byte-strided**: worker `L` searches the residue
`{L, L+256, L+512, ...}` — i.e. **the low byte of the nonce is the worker id**,
and the per-worker counter occupies the upper bytes.

With **64 workers**, only low-byte values `0..63` are ever assigned, so residues
`64..255` are never searched and **every winning nonce has its low byte in
`[0,63]` — header-nonce bits 6 and 7 are always 0.** That bit-6/7 gap is a pure
side effect of indexing 64 workers by the low byte; it is exactly the structure
seen in the early chain.

```
nonce =  [ counter : bits 8..31 ] [ 0 0 : bits 6,7 ] [ worker id : bits 0..5 ]
                                      ^^^ unused top 2 bits of a 64-entry lane byte
```

## What's here

| path | what |
|------|------|
| `cpp/early_miner.cpp`        | portable C++17 miner, `std::thread` × N workers |
| `cpp/early_miner_win32.cpp`  | Win32 `CreateThread` variant (older toolchains) |
| `cpp/Makefile`               | build |
| `python/early_miner.py`      | reference miner, `multiprocessing`, N lane-workers |
| `python/early_miner_gpu.py`  | optional CUDA (cupy) lane simulator |
| `docs/ALGORITHM.md`          | the nonce partition + why bits 6,7 = 0 |
| `examples/sample_output.txt` | example run |

## Build & run

C++:
```sh
cd cpp
make                      # g++ -O2 -std=c++17 -pthread
./early_miner             # mines demo blocks at an easy target, prints stats
```

Python:
```sh
python python/early_miner.py          # 64 lane-workers, easy target, prints stats
python python/early_miner_gpu.py      # optional, needs cupy + NVIDIA GPU
```

Both mine real blocks (real double-SHA-256) to an **easy demo target** by default
and report that 100% of winning nonces have bits 6,7 = 0 (low byte = worker id).

## Notes

- Default target is intentionally easy so the demo finishes in seconds; it is the
  *search structure*, not the difficulty, that produces the fingerprint.
- The number of workers is configurable; ≤64 workers ⇒ bits 6,7 = 0. With 32
  workers, bit 5 also stays 0; with 128, bits 6,7 are used again.
- Educational reconstruction only. Not optimized for real mining.

## License

MIT — see [LICENSE](LICENSE).
