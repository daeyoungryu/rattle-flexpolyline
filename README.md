# rattle-flexpolyline

Write a version-1 header and encode latitude, longitude and optional elevation or custom values. The third dimension code can be 0 (absent), 1, 2, 3, 6 or 7. Codes 4 and 5 are reserved. Rounding is nearest with ties to even. The benchmark uses n synthetic 3D points, precision 5 and altitude precision 1.

This is an encoder only. Use a list or tuple of at most 250,000 points, each a tuple or list. Supply finite floats or integers of absolute value at most 10,000,000. Precision fields are integers from 0 through 7. No geographic validity checks or projection are performed. Randomly scattered coordinates generate longer strings than short, smooth routes. Measure your own tracks before choosing a backend.

## Quick start

~~~python
from rattle_flexpolyline import encode

assert encode([(0, 0)], precision=5) == 'BFAA'
assert encode([], precision=0) == 'BA'
~~~

## Install

Use Python 3.10+ on Linux x86-64 with AVX2. Source builds require the [pinned unofficial rattleup release](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496) on PATH. Verify SHA-256 of the Linux archive before extracting it:
`71fce15c5c67b74e81a5236d9e5d1a3018adb6ad7244cd82bafa6cd810b3d78f`.
Keep the bundled compiler, library and notices together. In a virtual environment, run:

~~~sh
python -m pip install .
~~~

The wheel packages its own worker and toolchain notices. Each nonempty call starts a process. Use trusted local inputs. Small jobs may be faster in Python.

## Scope of verification

The proved function bounds each alphabet index and specifies how the continuation flag changes a five-bit payload. Quantization, differencing and the resulting stream are outside this proof. The build uses `rattle-run --proved --release`. The rest of the algorithm, I/O and Python adapter are tested, not formally proved. This is a mixed Rust-dialect and Rattle-dialect implementation.

## Reproduce

The reference is [flexpolyline 0.1.0](https://pypi.org/project/flexpolyline/0.1.0/). This is an independent implementation of the documented subset, not a replacement for the entire upstream package. No upstream implementation or dataset is bundled.

From a clean checkout with Python 3.12 and rustc 1.90.0 on PATH, run:

~~~sh
python -m pip install '.[test]'
python -I test_api.py
python -I test_api.py --bench
~~~

The benchmark generates deterministic inputs before timing. Every call is checked against the upstream result. Both compiled paths include conversion, process launch, I/O and output construction. The Rust control uses the same kernel with dialect declarations and proof annotations removed. The test command prints raw nanosecond samples. Shared host timings vary.

## Measurements

Wall time in milliseconds on one shared Linux x86_64 host. Python 3.12.16, rustc 1.90.0 (1159e78c4 2025-09-14), Rattle 3237c1496. Each time is the median of 16 calls. The last columns show the minimum speedup and time saved across four blocks, using the faster of the two Python medians in each block.

| n | Upstream | Specialized Python | Rust | Rattle | Min speedup | Min saved (ms) |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 0.0258 | 0.0223 | 1.9167 | 0.8495 | 0.0144x | -1.516 |
| 100000 | 264.5729 | 228.3571 | 50.4374 | 52.8775 | 4.1402x | 165.623 |

The large-input target is at least 2x speedup and 10 ms saved in every block. Startup dominates small inputs. Differences between the two compiled builds on this host do not establish a general speed advantage for either language.
