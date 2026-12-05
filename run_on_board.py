"""
run_on_board.py -- every measurement for the model that is on the board right now.

    python run_on_board.py --team 7 --port COM5

Run it once after uploading each model. It:
  1. reads INFO (which model, how big)
  2. streams your 120 held-out test windows and records the board's answers,
     once with every kernel the model can use (c; and for int8 also ansi and simd)
  3. puts the weights in flash, then SRAM, then PSRAM, and with every kernel times
     200 warm inferences and 100 cold ones (cache emptied before each)
and saves everything in results_<model>.json for the notebook.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from board_link import Board
from team_motion import GESTURES, get_window, test_list


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--team", type=int, required=True)
    ap.add_argument("--port", required=True)
    ap.add_argument("--warm", type=int, default=200)
    ap.add_argument("--cold", type=int, default=100)
    ap.add_argument("--expect", help="verify that the board is running this .npz file")
    ap.add_argument("--out", type=Path, help="destination for an independent repeat")
    a = ap.parse_args()
    if not (1 <= a.warm <= 100_000 and 1 <= a.cold <= 100_000):
        ap.error("--warm and --cold must both be between 1 and 100000")

    b = Board(a.port)
    info = b.info()
    name, kernels = info["model"], info["kernels"].split(",")
    if a.expect:
        expected = hashlib.sha256(Path(a.expect).read_bytes()).hexdigest()
        if info.get("model_sha256") != expected:
            raise RuntimeError(f"board fingerprint does not match {a.expect}; export and upload the model")
    print(f"board model: {name} ({info['model_type']}, {info['weight_bits']}-bit weights), "
          f"{info['model_bytes']:,} bytes of weights and biases")
    if name == "demo":
        print("  (this is the demo model: upload one of your own before you measure)")

    tl = test_list(a.team)
    windows = [get_window(a.team, w, test=True) for w, _ in tl]
    labels = np.array([GESTURES.index(g) for _, g in tl])

    res = dict(team=a.team, model=name, info=info, accuracy={}, answers={}, scores=None,
               bench=[], place_errors={}, bench_errors=[], stream_summary={})
    b.cmd("PLACE flash")
    for k in kernels:
        reply = b.cmd(f"KERNEL {k}")
        if not reply.startswith("OK"):
            raise RuntimeError(reply)
        print(reply)
        preds, summary = b.stream(windows)
        stats = dict(item.split("=", 1) for item in summary.split())
        if (len(preds) != len(labels) or stats.get("why") != "end"
                or int(stats["predictions"]) != len(labels)
                or int(stats["bad_crc"]) or int(stats["bad_len"])):
            raise RuntimeError(f"incomplete or corrupt board stream: {summary}")
        res["stream_summary"][k] = stats
        ans = np.array([p["cls"] for p in preds])
        res["accuracy"][k] = round(float((ans == labels).mean()), 4)
        res["answers"][k] = ans.tolist()
        if k == "c": res["scores"] = [[round(v, 5) for v in p["scores"]] for p in preds]
        print(f"  kernel {k:5s}: accuracy {res['accuracy'][k]:.3f} on {len(labels)} held-out windows")
    for k in kernels[1:]:
        same = int((np.array(res["answers"][k]) == np.array(res["answers"]["c"])).sum())
        print(f"  {k} gives the same answer as c on {same}/{len(labels)} windows")

    for place in ("flash", "sram", "psram"):
        r = b.cmd(f"PLACE {place}")
        if not r.startswith("OK"):
            res["place_errors"][place] = r
            print(f"  {r}")
            continue
        for k in kernels:
            reply = b.cmd(f"KERNEL {k}")
            if not reply.startswith("OK"):
                raise RuntimeError(reply)
            for cold, n in ((0, a.warm), (1, a.cold)):
                r = b.cmd(f"BENCH n={n} cold={cold}", timeout=120)
                if not r.startswith("BENCH"):
                    res["bench_errors"].append(dict(place=place, kernel=k, cold=cold, error=r))
                    print("  ", r)
                    continue
                d = dict(kv.split("=", 1) for kv in r[6:].split())
                if (d["place"], d["kernel"], int(d["cold"]), int(d["n"]), d["window"]) != (
                        place, k, cold, n, "last_streamed"):
                    raise RuntimeError(f"unexpected benchmark response: {r}")
                row = dict(place=place, kernel=k, cold=cold, n=n, window=d["window"],
                           avg_us=float(d["avg_us"]), min_us=int(d["min_us"]), max_us=int(d["max_us"]))
                res["bench"].append(row)
                print(f"  {place:5s} {k:5s} {'cold' if cold else 'warm'}: {row['avg_us']:9.1f} us average "
                      f"(min {row['min_us']}, max {row['max_us']})")
    b.cmd("PLACE flash")
    b.cmd("KERNEL c")
    b.close()
    out = a.out or Path(f"results_{name}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    pending = out.with_suffix(out.suffix + ".tmp")
    pending.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    pending.replace(out)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
