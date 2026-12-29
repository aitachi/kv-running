"""Offline short-answer proxies. No model forward pass, no raw text in the output."""
from pathlib import Path
import json
import sys

from tokenizers import Tokenizer

from engine_analysis import DATA, check, load
from stability_live import score


def evaluate(model):
    model = Path(model)
    tok = Tokenizer.from_file(str(model/"tokenizer.json"))
    local = DATA.parents[1]/"build"
    inputs = json.loads((local/("inputs-"+model.name)/"inputs.json").read_text())
    targets = {(r["group"], r["key"]):r for r in inputs if r["split"]=="test"}
    gsm = [json.loads(s)["answer"].split("####")[-1].strip().replace(",", "")
           for s in (local/"stability/gsm.jsonl").read_text().splitlines()]
    serial = load(model.name)["rows"][108:]
    fast = load(model.name, "-40")["fast"]
    batches = load(model.name, "-batch")["batches"]
    out = {}
    for kind, rows in [("serial",serial),("fast",fast)]:
        out[kind] = {}
        for group in ("gsm","squad"):
            records = [r for r in rows if r["group"] == group]
            check(len(records)==(108 if kind=="serial" else 36), "wrong question count")
            stats = {}
            for arm in records[0]["order"]:
                total = 0
                for r in records:
                    result = r[arm]
                    tokens = result["ids"] if kind=="fast" else result.get("retry",result["ids"])
                    total += score(targets[group,r["key"]],tok.decode(tokens))
                stats[arm] = total
            out[kind][group] = stats
    out["batch"] = {}
    for a in ("cold","warm","early"):
        out["batch"][a] = sum(score(dict(group="gsm", gold=[gsm[int(k)]]),tok.decode(ids))
                              for b in batches for k,ids in zip(b["keys"],b[a]["ids"]))
    return out


if __name__ == "__main__":
    results = {Path(m).name:evaluate(m) for m in sys.argv[1:]}
    check(len(results)==2,"pass both local model directories")
    (DATA/"quality.json").write_text(json.dumps(results,indent=2)+"\n")
