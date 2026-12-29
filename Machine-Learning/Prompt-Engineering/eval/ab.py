#!/usr/bin/env python3
"""A/B test prompts on local models through Ollama. Standard library only.

  ab.py selftest                              every grader must pass the right answer and fail a wrong one
  ab.py run -o OUT.jsonl -m MODEL[,MODEL] [--exp E1,E2] [--seeds 3] [--limit N]    resumable, appends
  ab.py report OUT.jsonl                      paired differences with a 95% bootstrap interval over tasks

E1 varies the system prompt (systems/*.md), E2 the wording of the task ("before" and "after" in tasks.jsonl),
E3 is a set of hard tasks with one prompt each, to compare models (not in the default --exp; use -j 1).
score = the answer is right, whatever surrounds it. strict = right and in exactly the requested form.
"""
import argparse, json, random, re, statistics as st, sys, time, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
OPTS = dict(num_ctx=8192, num_predict=1200, temperature=0.7, top_p=0.9)
EXP_OPTS = {"E3": dict(num_ctx=24576, num_predict=16000)}  # hard tasks need room to work; E1/E2 keep the published limit


def norm(s):
    return re.sub(r"[\s`*\"'.$]+$|^[\s`*\"'$]+", "", str(s).replace("$", "")).replace("zł", "").strip().lower()


def same(got, want):
    got, want = norm(got), norm(want)
    if re.fullmatch(r"-?\d+", want):
        n = re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"(?<=\d)[, ](?=\d{3}\b)", "", got))
        return len(n) == 1 and float(n[0]) == int(want)
    return re.sub(r"\s*,\s*", ",", got) == want


def final(text, tag=r"ANSWER"):
    m = re.findall(rf"{tag}\W*?:\s*(.+)", text)
    return (m[-1], True) if m else ((text.strip().splitlines() or [""])[-1], False)


def grade(t, variant, outs):
    text, want, g = outs[-1].strip(), t["answer"], t["grader"]
    if g == "answer":
        got, tagged = final(text)
        if t["variants"][variant].get("post") == "sum":
            got = sum(int(x) for x in re.findall(r"\d+", got))
        ok = same(got, want)
        return float(ok), float(ok and tagged)
    if g == "multi":
        got = [final(o) for o in outs] if len(outs) > 1 else [final(text, rf"ANSWER\W*{n}") for n in range(1, len(want) + 1)]
        ok = [same(a, w) for (a, _), w in zip(got, want)]
        return sum(ok) / len(ok), sum(o and tagged for o, (_, tagged) in zip(ok, got)) / len(ok)
    if g == "json":
        ok = all(re.search(rf"(?<![\w.]){re.escape(w)}(?![\w])", text, re.I) for w in want)
        try:
            strict = isinstance(json.loads(text), dict)
        except ValueError:
            strict = False
        return float(ok), float(ok and strict)
    if g == "bare":
        if re.fullmatch(r"-?\d+", str(want)):
            n = re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d{3}\b)", "", text))
            return float(bool(n) and float(n[-1]) == int(want)), float(text == str(want))
        return float(want in text), float(text == want)
    if g == "records":
        tail = re.split(r"ANSWER\W*?:", text)[-1]  # the working may hold brackets and draft arrays too
        try:
            got, end = json.JSONDecoder().raw_decode(tail[tail.index("["):])
        except ValueError:
            return 0.0, 0.0
        dump = lambda x: json.dumps(x, sort_keys=True)
        exact = dump(got) == dump(want)
        for r in got:  # added seconds are the right time in the wrong form
            if isinstance(r, dict) and isinstance(r.get("at"), str):
                r["at"] = re.sub(r"(T\d\d:\d\d):00$", r"\1", r["at"])
        return float(dump(got) == dump(want)), float(exact and "ANSWER:" in text and tail.strip()[end:] == "" and tail.strip()[0] == "[")
    if g == "bullets":
        lines = [l for l in text.splitlines() if l.strip()]
        ok = len(lines) == 3 and all(l.startswith("- ") and len(l[2:].split()) <= 8 for l in lines)
        return float(ok), float(ok)
    raise ValueError(g)


def chat(model, system, prompt, seed, opts={}):
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    body = dict(model=model, messages=msgs, stream=False, think=False, keep_alive="10m", options=dict(OPTS, seed=seed, **opts))
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.load(r)


def unload(model):
    """Free the model now: Ollama may otherwise keep the next one waiting until keep_alive runs out."""
    body = json.dumps(dict(model=model, keep_alive=0)).encode()
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/generate", body, {"Content-Type": "application/json"}), timeout=60).read()


def tasks(path=None):
    return [json.loads(l) for l in Path(path or HERE / "tasks.jsonl").read_text(encoding="utf-8").splitlines()]


def run(a):
    systems = {p.stem: p.read_text(encoding="utf-8").strip() for p in sorted((HERE / "systems").glob("*.md"))}
    out = Path(a.out)
    key = lambda r: (r["model"], r["system"], r["variant"], r["id"], r["seed"])
    done = {key(json.loads(l)) for l in out.read_text(encoding="utf-8").splitlines()} if out.exists() else set()
    todo, seen = [], defaultdict(int)
    for t in tasks(a.tasks):
        if t["exp"] in a.exp.split(",") and a.family and t["family"] not in a.family.split(","):
            continue
        if t["exp"] in a.exp.split(",") and seen[t["family"]] < a.limit:
            seen[t["family"]] += 1
            todo += [(s, v, t) for s in (systems if t["exp"] == "E1" else ["none"]) for v in t["variants"]]
    def one(job):
        model, s, v, t, seed = job
        t0, outs, tin, tout, cut = time.time(), [], 0, 0, False
        for p in t["variants"][v]["prompts"]:
            r = chat(model, systems[s], p, seed, EXP_OPTS.get(t["exp"], {}))
            outs.append(r["message"]["content"])
            tin += r.get("prompt_eval_count", 0)
            tout += r.get("eval_count", 0)
            cut |= r.get("done_reason") != "stop"
        score, strict = grade(t, v, outs)
        return dict(model=model, system=s, variant=v, id=t["id"], exp=t["exp"], family=t["family"], seed=seed, score=score,
                    strict=strict, tin=tin, tout=tout, cut=cut, sec=round(time.time() - t0, 2), outs=outs)

    with out.open("a", encoding="utf-8") as fh, ThreadPoolExecutor(a.jobs) as pool:
        for seed in range(1, a.seeds + 1):  # whole seeds first: an interrupted run is still balanced
            for model in a.models.split(","):
                jobs = [(model, s, v, t, seed) for s, v, t in todo if (model, s, v, t["id"], seed) not in done]
                for row in pool.map(one, jobs):
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    fh.flush()
                unload(model)


def boot(d, n=5000):
    rnd = random.Random(1)
    m = sorted(st.fmean(rnd.choices(d, k=len(d))) for _ in range(n))
    return st.fmean(d), m[int(.025 * n)], m[int(.975 * n)]


def report(a):
    rows = [json.loads(l) for l in Path(a.out).read_text(encoding="utf-8").splitlines()]
    print(f"{len(rows)} runs, {sum(r['cut'] for r in rows)} cut off, {sum(not r['outs'][-1].strip() for r in rows)} empty\n")

    def table(sel, arm, base, arms, title):
        cell = defaultdict(lambda: defaultdict(list))
        for r in sel:
            cell[r[arm]][r["id"]].append(r)
        print(f"| {title} | score | strict | Δ score [95% CI] | Δ strict [95% CI] | tokens in | tokens out |\n|---|--:|--:|--:|--:|--:|--:|")
        for x in arms:
            ids = [i for i in cell[x] if i in cell[base]]
            if not ids:
                continue
            f = lambda k, y: [st.fmean(r[k] for r in cell[y][i]) for i in ids]
            ds = ["–"] * 2 if x == base else ["{:+.1f} [{:+.1f}, {:+.1f}]".format(*(100 * z for z in boot([p - q for p, q in zip(f(k, x), f(k, base))])))
                                             for k in ("score", "strict")]
            print(f"| {x} | {100*st.fmean(f('score', x)):.1f} | {100*st.fmean(f('strict', x)):.1f} | {ds[0]} | {ds[1]} "
                  f"| {st.fmean(f('tin', x)):.0f} | {st.fmean(f('tout', x)):.0f} |")
        print()

    models = sorted({r["model"] for r in rows})
    for m in [None] + models:
        sel = [r for r in rows if m in (None, r["model"])]
        print(f"## {m or 'All models'}\n")
        e1 = [r for r in sel if r["exp"] == "E1"]
        if e1:
            table(e1, "system", "none", ["none", "oneline", "atomic", "szmelc", "placebo"], "system prompt")
        for fam in dict.fromkeys(r["family"] for r in sel if r["exp"] == "E2"):
            table([r for r in sel if r["family"] == fam], "variant", "before", ["before", "after"], fam)


    e3 = [r for r in rows if r["exp"] == "E3"]
    if e3:
        ms = list(dict.fromkeys(r["model"] for r in e3))  # the first model that ran is the baseline
        print("## E3, hard tasks: models against the first one\n")
        table(e3, "model", ms[0], ms, "all families")
        for fam in dict.fromkeys(r["family"] for r in e3):
            table([r for r in e3 if r["family"] == fam], "model", ms[0], ms, fam)


def selftest(a):
    bad = 0
    for t in tasks(a.tasks):
        for v, spec in t["variants"].items():
            w, g = t["answer"], t["grader"]
            wrong = str(w + 1) if isinstance(w, int) else "zzz"
            if g == "answer":
                good, evil = [f"Work: 3 + 4\n**ANSWER: {w}**"], [f"It is {w}, no:\nANSWER: {wrong}"]
            elif g == "multi" and len(spec["prompts"]) > 1:
                good, evil = [f"ANSWER: {x}" for x in w], ["ANSWER: zzz"] * len(w)
            elif g == "multi":
                good, evil = ["\n".join(f"ANSWER {n}: {x}" for n, x in enumerate(w, 1))], ["ANSWER 1: zzz"]
            elif g == "json":
                good, evil = [json.dumps(dict(host=w[0], port=int(w[1]), proto=w[2]))], ['{"host": "zzz"}']
            elif g == "records":
                good, evil = [f"Sorted [by date]: [1, 2]\nANSWER: {json.dumps(w)}"], [f"{json.dumps(w)}\nANSWER: {json.dumps(w[::-1])}"]
                loose = json.dumps([dict(x, at=x["at"] + ":00") for x in w])
                if grade(t, v, [f"ANSWER: {loose}"]) != (1.0, 0.0) or grade(t, v, [f"ANSWER:\n```json\n{json.dumps(w, indent=1)}\n```"]) != (1.0, 0.0):
                    bad += 1
                    print("FAIL loose form", t["id"])
            elif g == "bare":
                good, evil = [str(w)], [wrong]
            else:
                good, evil = ["- a b\n- c\n- d"], ["Sure:\n- a\n- b\n- c"]
            if grade(t, v, good) != (1.0, 1.0) or grade(t, v, evil)[0] != 0:
                bad += 1
                print("FAIL", t["id"], v, grade(t, v, good), grade(t, v, evil))
    print("selftest:", "ok" if not bad else f"{bad} failures")
    sys.exit(bool(bad))


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = ap.add_subparsers(required=True)
p = sub.add_parser("run"); p.set_defaults(f=run)
p.add_argument("-o", "--out", required=True); p.add_argument("-m", "--models", required=True)
p.add_argument("--exp", default="E1,E2"); p.add_argument("--seeds", type=int, default=3); p.add_argument("--limit", type=int, default=999)
p.add_argument("-j", "--jobs", type=int, default=4); p.add_argument("--family", help="only these families, comma-separated")
p.add_argument("--tasks", help="another tasks file (pilots)")
p = sub.add_parser("report"); p.set_defaults(f=report); p.add_argument("out")
p = sub.add_parser("selftest"); p.set_defaults(f=selftest); p.add_argument("--tasks")
args = ap.parse_args()
args.f(args)
