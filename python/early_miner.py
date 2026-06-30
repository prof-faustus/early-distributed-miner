"""
early_miner.py -- reference reconstruction of an early-Bitcoin distributed CPU
miner. N lane-workers (multiprocessing); worker L searches the nonce byte-residue
{L, L+256, L+512, ...} (low byte of the nonce = worker id). With N<=64 workers
every winning nonce has low byte in [0,63], so header bits 6,7 are always 0.

Usage:  python early_miner.py [n_workers] [n_blocks]      (defaults 64 1000)
Mines real blocks (double SHA-256) to an easy demo target and prints statistics.
Educational/historical reconstruction; no identity attribution.
"""
import sys, hashlib, struct, time
from concurrent.futures import ProcessPoolExecutor

CAP = 4096   # per-lane counter budget (12-bit easy demo target)


def lane_search(args):
    """One worker = one lane. Returns (template_id, counter, nonce) or None."""
    template_id, lane = args
    h = bytearray(80)
    h[36:40] = struct.pack("<I", template_id)     # distinct template
    for c in range(CAP):
        nonce = lane | (c << 8)                    # low byte = lane id
        h[76:80] = struct.pack("<I", nonce)
        d = hashlib.sha256(hashlib.sha256(bytes(h)).digest()).digest()
        if d[31] == 0 and (d[30] & 0xF0) == 0:     # top 12 bits of displayed hash zero
            return (template_id, c, nonce)
    return None


def main():
    n_workers = int(sys.argv[1]) if len(sys.argv) > 1 else 64
    n_blocks = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    procs = min(n_workers, 60)                     # Windows pool cap
    tasks = [(t, L) for t in range(n_blocks) for L in range(n_workers)]
    t0 = time.time()
    best = {}
    with ProcessPoolExecutor(max_workers=procs) as ex:
        for r in ex.map(lane_search, tasks, chunksize=n_workers):
            if r is None:
                continue
            tid, c, nonce = r
            if tid not in best or c < best[tid][0]:   # winner = smallest counter
                best[tid] = (c, nonce)
    nonces = [v[1] for v in best.values()]
    low = [x & 0xFF for x in nonces]
    ok = sum(1 for x in nonces if (x & 0xC0) == 0)
    n = len(nonces)
    print(f"early distributed miner: {n_workers} workers, {n} blocks mined "
          f"in {time.time()-t0:.0f}s")
    print(f"winning nonce low byte: min={min(low)} max={max(low)} (= worker id)")
    print(f"P(bits 6,7 = 0) = {ok}/{n} = {100.0*ok/n:.4f}%")


if __name__ == "__main__":
    main()
