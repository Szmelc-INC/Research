#!/usr/bin/env python3
"""Generate tasks.jsonl. Every answer is computed, never typed in. Fixed seed, so the set is reproducible."""
import contextlib, io, json, random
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

    q, a = shop()
    add("E2", "positive", i, {
        "before": f"{q} Do not explain. Do not write a sentence. Do not add units or any other text.",
        "after": f"{q} Reply with the number alone."}, a, "bare")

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

Path(__file__).with_name("tasks.jsonl").write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in OUT), encoding="utf-8")
print(len(OUT), "tasks")
