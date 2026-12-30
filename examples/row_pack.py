"""Place live projection rows by matching measured row responses. Single stream."""

import os
from collections import defaultdict, deque


def layout(batch, length, start, width):
    if not (0 <= start < length and 0 < width <= length - start and batch > 0):
        raise ValueError("invalid geometry")
    return [i * length + start + t for i in range(batch) for t in range(width)]


def assign(wanted, available):
    pools = defaultdict(deque)
    for i, v in enumerate(available):
        pools[v].append(i)
    slots = []
    for v in wanted:
        if not pools[v]:
            return None
        slots.append(pools[v].popleft())
    return slots


def heights(n, full):
    return sorted(
        {
            n,
            full,
            *[
                t
                for t in (
                    n + 16,
                    n + 32,
                    n + 64,
                    n + 128,
                    n + 256,
                    n + 512,
                    n + 1024,
                    1024,
                    1536,
                    2048,
                    3072,
                    4096,
                    6144,
                )
                if n < t < full
            ],
            *[
                (n + d - 1) // d * d
                for d in (64, 128, 256, 512)
                if (n + d - 1) // d * d <= full
            ],
        }
    )


def prepare(groups, data):
    import torch

    exhaustive = os.environ.get("KV_CHANNELS", "full") == "full"
    rng = torch.Generator(device="cuda").manual_seed(3761)
    summary = {}
    maps = {}
    grid = set()
    for x in data:
        b, l, s = len(x["ps"]), x["l"], x["s"]
        grid.update([(b, l, 0, l - s + 1), (b, l, l - s, s)])
    for key, mod in groups[0].items():
        row = torch.randn(
            1, mod.input_size, device="cuda", dtype=torch.float16, generator=rng
        )
        cache = {}

        def fingerprint(size, cache=cache, mod=mod, row=row):
            if size not in cache:
                out = mod(row.expand(size, -1).contiguous())[0]
                # Under a fixed kernel, equal responses must have the same fingerprint.
                # Collisions can only propose candidates. Check dense outputs below.
                if exhaustive:
                    values = []
                    # Bound temporary storage. Sum across every output channel.
                    weight = torch.arange(
                        1, out.size(1) + 1, device="cuda", dtype=torch.long
                    )
                    weight = (weight**3) % 2147483647
                    for part in out.split(256):
                        bits = part.contiguous().view(torch.int16).long()
                        values.append((bits * weight).sum(1))
                    values = torch.cat(values).tolist()
                else:
                    bits = out[:, :512].contiguous().view(torch.int16).long()
                    weight = torch.arange(
                        1, bits.size(1) + 1, device="cuda", dtype=torch.long
                    )
                    values = (bits * weight**3).sum(1).tolist()
                cache[size] = values
            return cache[size]

        for b, l, h, w in sorted(grid):
            full, n = b * l, b * w
            tag = f"{full}/{n}"
            pos = layout(b, l, h, w)
            refsig = fingerprint(full)
            wanted = [refsig[j] for j in pos]
            trials = []
            x = torch.randn(
                (full, mod.input_size),
                device="cuda",
                dtype=torch.float16,
                generator=rng,
            )
            idx = torch.tensor(pos, device="cuda")
            live = x.index_select(0, idx)
            ref = mod(x)[0].index_select(0, idx)
            del x
            candidates = heights(n, full)
            if exhaustive and os.environ.get("KV_GRID") != "coarse":
                candidates = sorted(
                    set(candidates) | set(range((n + 63) // 64 * 64, full, 64))
                )
            for m in candidates:
                sig = fingerprint(m)
                ids = assign(wanted, sig) if m < full else pos
                if ids is None:
                    trials.append([m, "capacity"])
                    continue
                slots = torch.tensor(ids, device="cuda")
                y = live.new_zeros((m, live.size(1)))
                y.index_copy_(0, slots, live)
                alt = mod(y)[0].index_select(0, slots)
                equal = torch.equal(ref, alt)
                del alt, y
                trials.append([m, "match" if equal else "reject"])
                if equal:
                    break
            if not trials or trials[-1][1] != "match":
                raise RuntimeError(f"no dense match for {tag}/{key}")
            direct = ids == list(range(n)) and m == n
            maps[tag, key] = (m, slots, direct)
            summary.setdefault(tag, {})[key] = {
                "rows": m,
                "channels": "all" if exhaustive else "512",
                "changes": [t for t in range(1, full) if refsig[t] != refsig[t - 1]],
                "direct": direct,
                "classes": len(set(refsig)),
                "native_mismatch": sum(
                    a != b for a, b in zip(wanted, fingerprint(n), strict=True)
                ),
                "slots": ids,
                "trials": trials,
                "method": type(mod.quant_method).__name__,
            }
            if os.getenv("KV_ROWS") == "fresh" and tag == "2048/1024":
                from slot_capacity import measure

                summary[tag][key]["capacity"] = measure(fingerprint, wanted)
            print("profile", tag, key, len(set(refsig)), m, direct, flush=True)
            del ref, live
    return summary, maps


def indexed(fn, count, target, slots):
    def forward(x):
        if x.shape[0] != count:
            return fn(x)
        tmp = x.new_zeros((target, x.shape[1]))
        tmp.index_copy_(0, slots, x)
        y, bias = fn(tmp)
        return y.index_select(0, slots), bias

    return forward
