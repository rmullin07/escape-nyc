"""Summarise an Unreal CSV profile: average and slowest 1% frame rate, hitches, busiest thread."""
import csv
import statistics as st
import sys

csv.field_size_limit(10 ** 8)
rows = list(csv.reader(open(sys.argv[1], encoding="utf-8", errors="replace")))
hi = max(range(len(rows)), key=lambda i: len(rows[i]) if "FrameTime" in rows[i] else 0)
head = rows[hi]


def col(name):
    if name not in head:
        return []
    k, out = head.index(name), []
    for r in rows[1:]:
        if len(r) > k and r is not head:
            try:
                out.append(float(r[k]))
            except ValueError:
                pass
    return out


f = col("FrameTime")
boot = max((i for i in range(min(20, len(f))) if f[i] > 1000), default=-1) + 1       # the map itself loads inside one of the first frames
skip = next((i for i in range(boot, len(f)) if sum(f[boot:i]) > 5000), 0)     # then 5 s of start-up loading
for tag, v in (("whole run", f), ("after 5 s", f[skip:])):
    if len(v) < 50:
        continue
    s = sorted(v)
    worst = s[-max(1, len(s) // 100):]
    print("%s: %d frames, %.1f s | average %.1f fps (%.2f ms) | slowest 1%% average %.1f fps (%.1f ms) | 99th pct %.1f ms | over 50 ms: %d, over 100 ms: %d, longest %.0f ms" % (
        tag, len(v), sum(v) / 1000, 1000 / st.mean(v), st.mean(v), 1000 / st.mean(worst), st.mean(worst), s[int(len(s) * .99)], sum(x > 50 for x in v), sum(x > 100 for x in v), s[-1]))
for n in ("GameThreadTime", "RenderThreadTime", "RHIThreadTime", "GPUTime", "MemoryFreeMB", "PhysicalUsedMB", "GPUMem/LocalUsedMB", "GPUMem/LocalBudgetMB", "DrawCall/Total", "RHI/DrawCalls"):
    v = col(n)[skip:]
    if v:
        print("  %-22s average %.2f  min %.2f  max %.2f" % (n, st.mean(v), min(v), max(v)))
gpu = sorted(((st.mean(col(h)[skip:] or [0]), h) for h in head if h.startswith("GPU/") and h != "GPU/Total"), reverse=True)[:10]
print("  GPU cost:", ", ".join("%s %.2f" % (h[4:], v) for v, h in gpu) or "not recorded")
