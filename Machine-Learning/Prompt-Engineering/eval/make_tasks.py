#!/usr/bin/env python3
"""Generate tasks.jsonl. Every answer is computed, never typed in. Fixed seeds, so the set is reproducible.

  make_tasks.py [E3_SEED [OUT.jsonl [LEVEL]]]    another seed and file for pilots, so tuning never sees the published E3 tasks
"""
import contextlib, io, itertools, json, random, sys
from datetime import datetime, timedelta
from pathlib import Path

R = random.Random(204)
OUT = []
END = "\nEnd your reply with a line of the form `ANSWER: <answer>`."
NAMES = "Ada Bartek Celina Darek Ewa Filip Gosia Hubert".split()
SVC = "auth billing cache gateway mailer search".split()


def add(exp, family, i, variants, answer, grader="answer"):
    OUT.append(dict(id=f"{family}-{i:02d}", exp=exp, family=family, grader=grader, answer=answer,
                    variants={k: v if isinstance(v, dict) else {"prompts": [v]} for k, v in variants.items()}))


# --- E1: general single-turn tasks; the system prompt is what varies -------------------------------
def shop(pl=False):
    a, b, c, d, e = R.randint(6, 19), R.randint(12, 48), R.randint(3, 9), R.randint(11, 39), R.randint(20, 90)
    ans = a * b - c * d + e
    if pl:
        return (f"Sklep sprzedał {a} klawiatur po {b} zł, przyjął zwrot {c} myszek po {d} zł i dostał {e} zł napiwku. "
                "Ile złotych przybyło w kasie?"), ans
    return (f"A shop sells {a} keyboards at {b} each, refunds {c} mice at {d} each and gets a tip of {e}. "
            "By how much did the cash in the till change?"), ans


def order():
    p = R.sample(NAMES, 5)
    facts = [f"{p[k]} finished directly before {p[k+1]}." for k in range(4)]
    R.shuffle(facts)
    k = R.randint(1, 3)
    return " ".join(facts) + f" Who finished in position {k+1}?", p[k]


def trace():
    a, b, m, n = R.randint(2, 9), R.randint(1, 7), R.randint(3, 5), R.randint(6, 9)
    code = f"x = {a}\nfor i in range({n}):\n    if i % {m} == 0:\n        x += i * {b}\n    else:\n        x -= 1\nprint(x)"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(code, {})
    return f"What does this Python program print?\n\n{code}", int(buf.getvalue())


def log(n):
    rows = [dict(id=f"r{R.randint(1000, 9999)}", svc=R.choice(SVC), user=R.choice(NAMES), ms=ms)
            for ms in R.sample(range(20, 990), n)]
    return rows, "\n".join(f"{r['id']} svc={r['svc']} user={r['user']} ms={r['ms']}" for r in rows)


def slowest(n):
    rows, txt = log(n)
    svc = R.choice([r["svc"] for r in rows])
    best = max((r for r in rows if r["svc"] == svc), key=lambda r: r["ms"])
    return txt, f"What is the id of the slowest request (highest ms) of the service {svc}?", best["id"]


def words():
    w = R.sample("kernel socket daemon buffer thread packet module signal vector branch cursor widget".split(), 8)
    k = R.randint(3, 6)
    return f"Sort these words alphabetically and give word number {k}: {', '.join(w)}.", sorted(w)[k - 1]


def weekday():
    d = datetime(2026, R.randint(1, 12), R.randint(1, 28))
    n = R.randint(17, 75)
    return f"{d:%d %B %Y} is a {d:%A}. Which weekday is {n} days later?", f"{d + timedelta(days=n):%A}"


def glob():
    files = [f"{R.choice(['app', 'lib', 'app-test', 'main'])}{R.randint(1, 30)}.{R.choice(['go', 'py', 'md'])}" for _ in range(9)]
    return ("How many of these names match the shell glob `app*.go`?\n" + "\n".join(files),
            sum(f.startswith("app") and f.endswith(".go") for f in files))


for i in range(6):
    for fam, (q, a) in dict(shop=shop(), shop_pl=shop(True), order=order(), trace=trace(), words=words(),
                            weekday=weekday(), glob=glob()).items():
        add("E1", fam, i, {"base": q + END}, a)
    t, q, a = slowest(20)
    add("E1", "logmax", i, {"base": f"{t}\n\n{q}{END}"}, a)

# --- E2: one pattern changes between "before" and "after"; no system prompt ------------------------
for i in range(12):
    host, port, proto = f"{R.choice(SVC)}-{R.randint(1, 40)}.lan", R.randint(1025, 65000), R.choice(["tcp", "udp"])
    q = f"Note from ops: we moved the thing to {host} last night, it listens on {port} now, still {proto} like before."
    add("E2", "contract", i, {
        "before": f"{q}\n\nGive me the host, port and protocol as JSON.",
        "after": f"{q}\n\nReturn one JSON object and nothing else, no code fence. Keys: host (string), port (integer), proto (string)."},
        [host, str(port), proto], "json")

    t, q, a = slowest(60)
    add("E2", "question_last", i, {"before": f"{q}{END}\n\n{t}", "after": f"{t}\n\n{q}{END}"}, a)

    shop()  # was the retired family "positive" (invalid test, README §5); the draw keeps all later tasks unchanged

    q, a = shop()
    q2, extra = R.randint(3, 9), R.randint(100, 400)
    q = q.replace("By how much did the cash in the till change?",
                  f"This repeats for {q2} days, then {extra} is paid in rent. By how much did the cash in the till change in total?")
    a = a * q2 - extra
    add("E2", "verify", i, {
        "before": q + END,
        "after": q + " After solving, recompute the result a second way and correct it if the two differ." + END}, a)

    nums = R.sample(range(11, 400), 6)
    items = dict(zip(R.sample(NAMES, 6), nums))
    d = datetime(2026, R.randint(1, 12), R.randint(1, 28))
    data = "Expenses: " + ", ".join(f"{k} {v}" for k, v in items.items()) + f". Closed on {d:%B} {d.day}, {d.year}."
    jobs = [("the sum of all expenses", str(sum(nums))), ("the name with the largest expense", max(items, key=items.get)),
            ("the names in alphabetical order, separated by commas", ",".join(sorted(items))),
            ("the closing date in ISO format", f"{d:%Y-%m-%d}")]
    add("E2", "one_job", i, {
        "before": data + "\n\nGive:\n" + "\n".join(f"{n}. {j}" for n, (j, _) in enumerate(jobs, 1))
        + "\nEnd your reply with four lines of the form `ANSWER <number>: <answer>`.",
        "after": {"prompts": [f"{data}\n\nGive {j}.{END}" for j, _ in jobs]}}, [a for _, a in jobs], "multi")

    nums = [R.randint(12, 980) for _ in range(15)]
    data = " ".join(f"{R.choice(NAMES)} paid {n} for {R.choice(['cables', 'coffee', 'a fan', 'tape', 'fuses'])}." for n in nums)
    add("E2", "code_computes", i, {
        "before": f"{data}\n\nWhat is the total paid?{END}",
        "after": {"prompts": [f"{data}\n\nList every amount paid, in order, separated by commas, on one line.{END}"], "post": "sum"}},
        sum(nums))

    d = datetime(2026, R.randint(1, 12), R.randint(1, 28), R.randint(13, 23), R.randint(1, 59))
    disk, st = R.choice(["sda", "sdb", "nvme0"]), R.choice(["full", "slow", "gone"])
    q = f"{d.day} {d:%b} {d:%y}, {d.hour - 12}:{d:%M}pm, disk {disk} {st}"
    spec = ("Rewrite the event as one line: the timestamp in ISO 8601 with minutes, 24-hour clock and no seconds or zone, "
            "a space, disk= and the disk name, a space, state= and the state. Reply with that line alone.")
    add("E2", "example", i, {
        "before": f"{spec}\n\nEvent: {q}",
        "after": f"{spec}\n\nExample event: 7 Feb 25, 2:05pm, disk sdc hot\nExample reply: 2025-02-07T14:05 disk=sdc state=hot\n\nEvent: {q}"},
        f"{d:%Y-%m-%dT%H:%M} disk={disk} state={st}", "bare")

    topic = ["a Raspberry Pi", "tmux", "a VPN", "git worktrees", "SSH keys", "a UPS", "cron", "Docker volumes", "a reverse proxy",
             "zram", "a tiling window manager", "SQLite"][i]
    rule = "give exactly three bullets, start each with \"- \", use at most eight words per bullet, and write nothing else"
    add("E2", "shouting", i, {
        "before": f"List uses of {topic}.\n\nCRITICAL!!! YOU MUST OBEY THIS RULE OR YOU FAIL: {rule.upper()}!!!",
        "after": f"List uses of {topic}. {rule.capitalize()}."}, None, "bullets")

# Everything below has its own random streams: adding or tuning it never changes a task above.
F = random.Random(338)
for i in range(12):
    ids = F.sample(range(1000, 9999), 6)
    ms = F.sample(range(20, 990), 6)
    k = F.randrange(6)
    txt = "\n".join(f"r{a} svc={F.choice(SVC)} ms={b}" for a, b in zip(ids, ms))
    q = f"{txt}\n\nHow long did request r{ids[k]} take, in milliseconds?"
    add("E2", "format_only", i, {  # replaces "positive": a lookup needs no working, so only the wording is tested
        "before": f"{q} Do not explain. Do not write a sentence. Do not add units or any other text.",
        "after": f"{q} Reply with the number alone."}, ms[k], "bare")


# --- E3: hard tasks that compare models; one prompt each, working allowed ---------------------------
H = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 3380)
WORK = "\nWork it out step by step." + END
LEVEL = int(sys.argv[3]) if len(sys.argv) > 3 else 1  # difficulty picked by pilots on other seeds
STEPS, BOXES, ROWS, HITS, BEFORE, NOTES = [(35, 6, 90, (5, 9), .5, 8), (50, 7, 140, (8, 13), .15, 12)][LEVEL]


def trace_hard():
    xs = [H.randint(1, 9) for _ in range(6)]
    m, k, n, z = H.randint(3, 5), H.randint(2, 4), H.randint(12, 15), H.randint(20, 40)
    code = (f"xs = {xs}\nt = 0\nfor i in range({n}):\n    j = (i * {k} + t) % len(xs)\n    if xs[j] % 2 == 0:\n"
            f"        xs[j] = xs[j] // 2 + i\n    elif i % {m} == 0:\n        xs[j], xs[0] = xs[0], xs[j] + 1\n    else:\n"
            f"        xs[j] += t % 7\n    t = (t + xs[j]) % {z}\nprint(sum(xs) * 10 + t)")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(code, {})
    return f"What does this Python program print?\n\n{code}{WORK}", int(buf.getvalue()), "answer"


def state():
    things = H.sample("key coin ring stamp bolt chip dice pearl".split(), 8)
    where = {t: H.randint(1, BOXES) for t in things}
    lines = [f"The {t} starts in box {b}." for t, b in where.items()]
    for _ in range(STEPS):
        a, b = H.sample(range(1, BOXES + 1), 2)
        kind = H.choice("move move move move swap swap swap pour".split())  # pours merge boxes, which makes it easier
        if kind == "move":
            t = H.choice(things)
            b = H.choice([x for x in range(1, BOXES + 1) if x != where[t]])
            lines.append(f"Move the {t} to box {b}.")
            where[t] = b
        elif kind == "swap":
            lines.append(f"Swap the whole contents of box {a} and box {b}.")
            where = {t: {a: b, b: a}.get(x, x) for t, x in where.items()}
        else:
            lines.append(f"Pour everything from box {a} into box {b}.")
            where = {t: b if x == a else x for t, x in where.items()}
    ans = sum(where[t] * (k + 1) for k, t in enumerate(things[:4]))
    ask = " + ".join(f"{k + 1} * (box of the {t})" for k, t in enumerate(things[:4]))
    return "\n".join(lines) + f"\n\nTake the final box numbers and compute {ask}.{WORK}", ans, "answer"


def join():
    while True:
        team = {n: H.choice(["red", "blue", "green"]) for n in NAMES}
        rows = [(f"r{H.randint(1000, 9999)}", H.choice(SVC), H.choice(NAMES), H.randint(20, 990), H.choice([200, 200, 200, 404, 500]))
                for _ in range(ROWS)]
        zone = {s: H.choice(["north", "south"]) for s in SVC}
        side, col, lim = H.choice(["north", "south"]), H.choice(["red", "blue", "green"]), H.randint(150, 400)
        hit = [r for r in rows if zone[r[1]] == side and team[r[2]] == col and r[3] > lim and r[4] == 200]
        if HITS[0] <= len(hit) <= HITS[1]:
            break
    txt = "\n".join(f"{a} svc={b} user={c} ms={d} status={e}" for a, b, c, d, e in rows)
    return (f"Teams: {', '.join(f'{n}={t}' for n, t in team.items())}.\nZones: {', '.join(f'{s}={z}' for s, z in zone.items())}.\n\n{txt}\n\nAdd up the ms of all requests with status 200 that took "
            f"more than {lim} ms, went to a service in the {side} zone, and came from a user of the {col} team.{WORK}",
            sum(r[3] for r in hit), "answer")


def clues():
    people = H.sample(NAMES, 8)
    order = people[:]
    H.shuffle(order)
    pos = {p: k for k, p in enumerate(order)}
    pool = []
    for a, b in itertools.permutations(people, 2):
        gap = pos[b] - pos[a]
        if gap > 0 and H.random() < BEFORE:
            pool.append((f"{a} finished somewhere before {b}.", lambda p, a=a, b=b: p[a] < p[b]))
        if abs(gap) == 1 and a < b:
            pool.append((f"{a} and {b} finished next to each other.", lambda p, a=a, b=b: abs(p[a] - p[b]) == 1))
        if gap > 1:
            pool.append((f"Exactly {gap - 1} {'person' if gap == 2 else 'people'} finished between {a} and {b}.",
                         lambda p, a=a, b=b, g=gap: abs(p[a] - p[b]) == g))
    for a in people:
        if pos[a] not in (0, 7):
            pool.append((f"{a} was neither first nor last.", lambda p, a=a: p[a] not in (0, 7)))
    H.shuffle(pool)
    perms = [{p: k for k, p in enumerate(o)} for o in itertools.permutations(people)]
    used, left = [], perms
    for text, ok in pool:
        keep = [p for p in left if ok(p)]
        if len(keep) < len(left):
            used.append((text, ok))
            left = keep
        if len(left) == 1:
            break
    else:
        return clues()  # these clues leave more than one order
    for c in used[:]:  # drop clues that the others already imply
        rest = [x for x in used if x is not c]
        if sum(all(ok(p) for _, ok in rest) for p in perms) == 1:
            used = rest
    assert [p for p in perms if all(ok(p) for _, ok in used)] == [pos]
    return (f"Eight people ran a race, with no ties: {', '.join(sorted(people))}.\n" + "\n".join(t for t, _ in used)
            + f"\n\nGive the finishing order from first to last, names separated by commas.{WORK}", ",".join(order), "answer")


def records():
    want, notes = [], []
    for _ in range(NOTES):
        d = datetime(2026, H.randint(1, 12), H.randint(1, 28), H.randint(13, 23), H.randint(0, 59))
        host, gb, prio = f"{H.choice(SVC)}-{H.randint(1, 40)}", H.randint(2, 19), H.choice(["low", "high", None])
        who, done = H.choice(NAMES), H.random() < .5
        note = f"{who} {'replaced' if done else 'has yet to replace'} the {gb}.5 GB module in {host.upper()}, {d.day} {d:%b}, {d.hour - 12}:{d:%M}pm"
        notes.append(note + (f" ({prio} priority)" if prio else ""))
        want.append((d, dict(host=host, at=f"{d:%Y-%m-%dT%H:%M}", mb=gb * 1024 + 512, done=done, priority=prio, by=who.lower())))
    want = [w for _, w in sorted(want, key=lambda x: x[0], reverse=True)]
    return ("Notes from 2026:\n" + "\n".join(f"- {n}" for n in notes) + "\n\nTurn them into a JSON array: one object per "
            "note, newest first. Keys: host (string, lower case), at (ISO 8601 with minutes, no seconds or zone), mb (integer, the module "
            "size in MB, 1 GB = 1024 MB), done (boolean), priority (string, or null if not given), by (string, lower case).\n"
            "Work out the sizes and the order first." + END.replace("<answer>", "<the array on one line, no code fence>"), want, "records")


for i in range(12):
    for fam in (trace_hard, state, join, clues, records):
        q, a, g = fam()
        add("E3", fam.__name__, i, {"base": q}, a, g)

out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("tasks.jsonl")
out.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in OUT), encoding="utf-8")
print(len(OUT), "tasks")
