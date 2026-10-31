import os, sys, time

paths = sys.argv[1:] or ["/etc/passwd"]
for p in paths:
    n = 100
    t0 = time.perf_counter()
    for _ in range(n):
        os.stat(p)
    dt = time.perf_counter() - t0
    print(f"{p}  {dt:.3f}s  {dt/n*1000:.2f}ms/次")
