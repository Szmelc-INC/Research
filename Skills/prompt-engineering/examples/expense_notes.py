#!/usr/bin/env python3
"""Fix a bad prompt one change at a time and A/B every version on fixed, generated tasks. Standard library only.

  python3 -I expense_notes.py --check                     grader self-test, no model needed
  python3 -I expense_notes.py qwen3.5:4b [MODEL …]        run on local Ollama models (temperature 0)
  python3 -I expense_notes.py --show 3 qwen3.5:4b         also print the first 3 failures of each version
  python3 -I expense_notes.py --cache FILE qwen3.5:4b     keep the answers, so a changed grader needs no new run

fields = valid JSON with the agreed keys, and every value right apart from the total.
usable = the program gets the record it needs: fields, and the total is right too.
"""
import argparse, datetime as dt, json, os, random, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor

CACHE, CACHE_FILE, LOCK = {}, None, threading.Lock()
NAMES = "Ada Bartek Celina Darek Ewa Filip Gosia Hubert".split()
THINGS = "tape fuses cables fans screws bulbs paint glue hinges filters".split()


def note(rng):
    d = dt.date(2025, 1, 1) + dt.timedelta(rng.randrange(700))
    who, things = rng.choice(NAMES), rng.sample(THINGS, 4)
    items = [dict(name=t, qty=rng.randint(2, 19), price=rng.randint(11, 98)) for t in things]
    when = rng.choice([f"{d.day} {d:%b} {d:%y}", f"{d:%B} {d.day}, {d.year}", f"{d.day}.{d.month:02}.{d.year}"])
    a, b, c, e = (f"{i['qty']} {i['name']} at {i['price']} each" for i in items)
    text = rng.choice([
        f"{who} here, {when}. Bought {a}, {b} and {c}. Oh, and {e}.",
        f"{when}: {a}; {b}; {c}; {e}. Paid by {who}, please refund.",
        f"Hi, on {when} I picked up {a} and {b}, later also {c} plus {e}. Thanks, {who}"])
    total = sum(i["qty"] * i["price"] for i in items)
    return text, dict(date=d.isoformat(), paid_by=who, items=items, total=total)


VAGUE = "Extract the expense note below as JSON with the date, who paid, the items and the total."
CONTRACT = """Extract the expense note below.
Return one JSON object and nothing else, no code fence. Keys:
- date (string, YYYY-MM-DD)
- paid_by (string)
- items (array of objects: name (string), qty (integer), price (integer, for one piece))"""
TOTAL = "\n- total (integer, the sum of qty × price over all items)"
SHOUT = "You are a WORLD-CLASS accountant. BE EXTREMELY BRIEF!!! NEVER make a mistake!!!\n\n"
RECHECK = "\n\nDouble-check your work before you reply."
DATE_RULE = "\nDates written with dots are day.month.year."
EX_NOTE = "Example note: 7 Feb 25: 3 nails at 12 each; 2 brushes at 30 each. Paid by Iga."
EX_ITEMS = '{"date": "2025-02-07", "paid_by": "Iga", "items": [{"name": "nails", "qty": 3, "price": 12}, {"name": "brushes", "qty": 2, "price": 30}]'


def prompt(contract=True, example=True, code_sums=True, plain=True, date_rule=False, code_dates=True):
    p = (CONTRACT + ("" if code_sums else TOTAL)) if contract else VAGUE
    if contract is False and code_sums:
        p = p.replace(", the items and the total", " and the items")
    p += DATE_RULE if date_rule else ""
    p = p if plain else SHOUT + p + RECHECK
    if example:
        p += f"\n\n{EX_NOTE}\nExample reply: {EX_ITEMS}{'' if code_sums else ', \"total\": 96'}}}"
    if code_dates:
        p = p.replace("YYYY-MM-DD", "copied exactly as written in the note").replace('"2025-02-07"', '"7 Feb 25"')
    return p, code_sums


VERSIONS = {
    "0 vague, loud": prompt(False, False, False, False, code_dates=False),
    "1 + contract": prompt(True, False, False, False, code_dates=False),
    "2 + example": prompt(True, True, False, False, code_dates=False),
    "3 + code sums": prompt(True, True, True, False, code_dates=False),
    "4 + plain wording": prompt(code_dates=False),
    "5 + date rule": prompt(date_rule=True, code_dates=False),
    "6 rule → code dates": prompt(),
    "final − contract": prompt(contract=False),
    "final − example": prompt(example=False),
}


def iso(text):
    for form in ("%Y-%m-%d", "%d %b %y", "%B %d, %Y", "%d.%m.%Y"):
        try:
            return dt.datetime.strptime(text, form).date().isoformat()
        except ValueError:
            pass
    return text


def grade(out, want, code_sums):
    """(fields, usable). The program parses the date, and adds the total itself when code_sums is set."""
    try:
        r = json.loads(out)
        r["date"] = iso(r["date"])
        if code_sums:
            r["total"] = sum(i["qty"] * i["price"] for i in r["items"])
        return set(r) == set(want) and all(r[k] == want[k] for k in want if k != "total"), r == want
    except (ValueError, KeyError, TypeError, AttributeError):
        return False, False


def ask(model, text):
    if (model, text) not in CACHE:
        CACHE[model, text] = generate(model, text)
        if CACHE_FILE:
            with LOCK, open(CACHE_FILE, "a") as f:
                f.write(json.dumps([model, text, CACHE[model, text]]) + "\n")
    return CACHE[model, text]


def generate(model, text):
    body = dict(model=model, stream=False, think=False, keep_alive="5m", messages=[dict(role="user", content=text)],
                options=dict(temperature=0, seed=1, num_ctx=4096, num_predict=800))
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.load(r)
    return d["message"]["content"], d["prompt_eval_count"], d["eval_count"]


def interval(diffs, rng, n=4000):
    b = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(n))
    return b[int(n * .025)], b[int(n * .975)]


def run(model, versions, notes, show, pool):
    prev = None
    print(f"\n{model}\n\n| version | fields | usable | Δ usable vs last kept [95% CI] | tokens in / out |\n|---|--:|--:|--:|--:|")
    fails = []
    for v in versions:
        text, code_sums = VERSIONS[v]
        outs = list(pool.map(lambda n: ask(model, f"{text}\n\nNote: {n[0]}"), notes))
        g = [grade(o[0], n[1], code_sums) for o, n in zip(outs, notes)]
        use = [100 * b for _, b in g]
        ref = prev if not v.startswith("final") else final
        delta = "" if ref is None else "{:+.0f} [{:+.0f}, {:+.0f}]".format(
            sum(map(float.__sub__, map(float, use), map(float, ref))) / len(use),
            *interval([a - b for a, b in zip(use, ref)], random.Random(0)))
        mean = lambda k: sum(o[k] for o in outs) / len(outs)
        print(f"| {v} | {100 * sum(a for a, _ in g) / len(g):.0f} % | {sum(use) / len(use):.0f} % | {delta} | {mean(1):.0f} / {mean(2):.0f} |", flush=True)
        fails += [f"[{v}] want {json.dumps(n[1])}\n  got {o[0]!r}" for o, n, s in zip(outs, notes, g) if not s[1]][:show]
        if v.startswith("5"):
            continue  # undone: the next version starts from 4 again
        if not v.startswith("final"):
            prev = final = use
    print(*fails, sep="\n")


def check():
    text, want = note(random.Random(0))
    bare = {k: v for k, v in want.items() if k != "total"}
    assert grade(json.dumps(want), want, False) == (True, True)
    assert grade(json.dumps(bare), want, True) == (True, True)
    assert grade("```json\n" + json.dumps(want) + "\n```", want, False) == (False, False)
    assert grade(json.dumps(dict(want, total=want["total"] + 1)), want, False) == (True, False)
    assert grade(json.dumps(dict(want, date="28 Jan")), want, False) == (False, False)
    assert [iso(x) for x in ("2.08.2025", "7 Feb 25", "May 18, 2025")] == ["2025-08-02", "2025-02-07", "2025-05-18"]
    assert grade("sorry", want, True) == (False, False)
    assert grade('{"items": "none"}', want, True) == (False, False)
    print("grader ok\n\nexample note:", text)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("models", nargs="*")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--cache", default=None)
    a = ap.parse_args()
    CACHE_FILE = a.cache
    if a.cache and os.path.exists(a.cache):
        with open(a.cache) as f:
            CACHE = {(m, t): o for m, t, o in map(json.loads, f)}
    check() if a.check or not a.models else None
    dev = [note(random.Random(i)) for i in range(20)]
    held = [note(random.Random(5000 + i)) for i in range(20)]
    with ThreadPoolExecutor(4) as pool:
        for m in a.models:
            run(m, list(VERSIONS), dev, a.show, pool)
            print("\nHeld-out notes, used once:", end="")
            run(m, ["0 vague, loud", "6 rule → code dates"], held, 0, pool)
