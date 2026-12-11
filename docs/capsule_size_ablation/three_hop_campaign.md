# 3-hop push campaign results (locked test, 2026-12-11)

Final predeclared campaign: 4 delivery arms × 2 budgets × 4 readers = 16 dev cells; top-2 by overall dev F1 passing gates G1-G4; ONE locked test read.

## Dev ranking (top cells)

| rank | arm | budget | reader | overall F1 | 1-hop | 2-hop | 3-hop | EM | p50 | p95 | overflow |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | deep_h5_900_3200b30 | 32000 | lexbeam | 0.7492 | 0.927 | 0.816 | 0.505 | 0.593 | 24.1ms | 68.6ms | 0 |
| 2 | deep_h5_900_3200b30 | 32000 | lexbeam2step | 0.7492 | 0.927 | 0.816 | 0.505 | 0.593 | 28.2ms | 82.2ms | 0 |
| 3 | deep_h5_900_3200b30 | 32000 | repair | 0.7470 | 0.927 | 0.816 | 0.498 | 0.593 | 24.8ms | 72.7ms | 0 |
| 4 | deep_h5_900_3200b30 | 32000 | repair2step | 0.7470 | 0.927 | 0.816 | 0.498 | 0.593 | 25.8ms | 86.4ms | 0 |
| 5 | deep_h4_750_2700b30 | 32000 | repair | 0.7341 | 0.928 | 0.826 | 0.449 | 0.570 | 27.0ms | 77.4ms | 0 |
| — | deep_h5_900_3200b30 | 48000 | repair | 0.7741 | 0.925 | 0.847 | 0.551 | 0.597 | 26.3ms | 50.8ms | 0 (DIAGNOSTIC, not test-eligible) |

Gates applied: G1 (3-hop +5 over h4_750:24k:repair: 0.427): all top-4 pass. G2 (1-hop ≥80%): all pass. G3 (p95 < 200ms, overflow <5%): all pass. G4 (build inside 360s): all pass.

## Locked test read (top-2)

Only two combos made it through all gates with headroom; they are identical on the frozen 300 test:

| arm | budget | reader | overall F1 | 1-hop | 2-hop | 3-hop | EM | p50 | p95 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| deep_h5_900_3200b30 | 32000 | lexbeam | 0.7315 | 0.826 | 0.801 | **0.569** | 0.537 | 19.9ms | 40.5ms |
| deep_h5_900_3200b30 | 32000 | lexbeam2step | 0.7315 | 0.826 | 0.801 | 0.569 | 0.537 | 21.8ms | 43.2ms |

lexbeam wins by latency (p50 19.9ms vs 21.8ms). lexbeam2step is a tie — the compose step never fires because the lookahead gate and lexical ranking converge on the same path. **Winner: deep_h5_900_3200b30 / 32k / lexbeam.**

## Overall comparison table (Section A — self-run, comparable)

All rows: frozen 300 MetaQA vanilla test, shared LAYA symbolic reader/scorer.

| System | 1-hop | 2-hop | 3-hop | overall F1 | EM | p50 | speed vs MS | Δ vs MS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MS-GraphRAG standard | 81.4% | 32.6% | 5.6% | 39.9% | 33.3% | 1073ms | 1× | — |
| MS-GraphRAG anchored | 82.4% | 32.6% | 5.6% | 40.2% | 33.3% | 1148ms | 1× | +0.3 |
| Capsule radius3 original | 75.0% | 75.5% | 24.8% | 60.8% | 49.0% | 6.2ms | ~173× | +20.9 |
| Capsule fixed (cap24 + graceful 12k) | 81.4% | 82.3% | 35.0% | 66.2% | 51.0% | 5.6ms | ~191× | +26.3 |
| Capsule DEEP (h4_750 / 24k / repair) | 83.4% | 83.5% | 47.1% | 71.3% | 54.3% | 15.4ms | ~70× | +31.5 |
| **Capsule NEXT-GEN (h5_900 / 32k / lexbeam)** | **82.6%** | **80.1%** | **56.9%** | **73.2%** | **53.7%** | **19.9ms** | **~54×** | **+33.3** |

Δ = overall F1 minus MS standard (39.9%). Speed-ratio = MS standard p50 / row p50.

**3-hop delta: +9.8 pts over DEEP** (47.1 → 56.9). Overall F1 +2.0 pts. Latency +4.5 ms (15.4 → 19.9). Still ~54× faster than MS.

## Section B — paper-reported context only (do not compare)

These rows use Hits@1 on the full MetaQA vanilla test (~39K questions) with a 70B-class/GPT-4 backbone. NOT our frozen 300. NOT reader-F1. Context only.

| System | 1-hop | 2-hop | 3-hop | overall | EM | p50 | source |
|---|---:|---:|---:|---:|---:|---:|---|
| SimGRAG (12-shot, Llama3-70B) | 98.0 | 98.4 | 97.8 | n/a | n/a | 9.0-11.9 s | arXiv:2412.15272 Table 1 |
| G-Retriever (oracle + GPT-4) | 98.5 | 87.6 | 54.9 | n/a | n/a | 4.1-4.4 s | SimGRAG Table 1 (reported) |
