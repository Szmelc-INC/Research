"""Model collapse, T-0223 part 2: Zipf rare modes and a character trigram loop.

Each generation REPLACES the model (fresh counts) and trains only on that generation's data.
Derived from a WrAPI draft whose trigram loop accumulated counts across generations; fixed here.
"""
from __future__ import annotations

import bisect
import math
import random
import statistics

CORPUS = (
    "When in the Course of human events, it becomes necessary for one people to dissolve the "
    "political bands which have connected them with another, and to assume among the powers of "
    "the earth, the separate and equal station to which the Laws of Nature and of Nature's God "
    "entitle them, a decent respect to the opinions of mankind requires that they should declare "
    "the causes which impel them to the separation. We hold these truths to be self-evident, "
    "that all men are created equal, that they are endowed by their Creator with certain "
    "unalienable Rights, that among these are Life, Liberty and the pursuit of Happiness. "
    "We the People of the United States, in Order to form a more perfect Union, establish "
    "Justice, insure domestic Tranquility, provide for the common defence, promote the general "
    "Welfare, and secure the Blessings of Liberty to ourselves and our Posterity, do ordain and "
    "establish this Constitution for the United States of America. "
    "Four score and seven years ago our fathers brought forth on this continent, a new nation, "
    "conceived in Liberty, and dedicated to the proposition that all men are created equal. Now "
    "we are engaged in a great civil war, testing whether that nation, or any nation so "
    "conceived and so dedicated, can long endure. We are met on a great battlefield of that war. "
    "We have come to dedicate a portion of that field, as a final resting place for those who "
    "here gave their lives that that nation might live. It is altogether fitting and proper that "
    "we should do this. But, in a larger sense, we can not dedicate, we can not consecrate, we "
    "can not hallow this ground. The brave men, living and dead, who struggled here, have "
    "consecrated it, far above our poor power to add or detract. The world will little note, nor "
    "long remember what we say here, but it can never forget what they did here. It is for us "
    "the living, rather, to be dedicated here to the unfinished work which they who fought here "
    "have thus far so nobly advanced. It is rather for us to be here dedicated to the great task "
    "remaining before us, that from these honored dead we take increased devotion to that cause "
    "for which they gave the last full measure of devotion, that we here highly resolve that "
    "these dead shall not have died in vain, that this nation, under God, shall have a new birth "
    "of freedom, and that government of the people, by the people, for the people, shall not "
    "perish from the earth. "
    "Alice was beginning to get very tired of sitting by her sister on the bank, and of having "
    "nothing to do: once or twice she had peeped into the book her sister was reading, but it "
    "had no pictures or conversations in it, and what is the use of a book, thought Alice, "
    "without pictures or conversations? So she was considering in her own mind, as well as she "
    "could, for the hot day made her feel very sleepy and stupid, whether the pleasure of making "
    "a daisy-chain would be worth the trouble of getting up and picking the daisies, when "
    "suddenly a White Rabbit with pink eyes ran close by her. "
    "To be, or not to be, that is the question: Whether 'tis nobler in the mind to suffer the "
    "slings and arrows of outrageous fortune, or to take arms against a sea of troubles, and by "
    "opposing end them. To die, to sleep, no more; and by a sleep to say we end the heart-ache "
    "and the thousand natural shocks that flesh is heir to: 'tis a consummation devoutly to be "
    "wish'd. To die, to sleep; to sleep, perchance to dream, ay, there's the rub; for in that "
    "sleep of death what dreams may come, when we have shuffled off this mortal coil, must give "
    "us pause."
)

HOLDOUT = (
    "There's a certain Slant of light, Winter Afternoons, That oppresses, like the Heft Of "
    "Cathedral Tunes. Heavenly Hurt, it gives us, We can find no scar, But internal difference, "
    "Where the Meanings, are. None may teach it Any, 'Tis the Seal Despair, An imperial "
    "affliction Sent us of the Air. When it comes, the Landscape listens, Shadows hold their "
    "breath, When it goes, 'tis like the Distance On the look of Death. O Captain! my Captain! "
    "our fearful trip is done, The ship has weather'd every rack, the prize we sought is won."
)

TRAIN_LEN = 3500        # characters of training text per generation
NGEN_NGRAM = 10         # generations for the n-gram experiment
NGEN_RARE = 20          # generations for the rare-modes experiment


def zipf_weights(k, s=1.0):
    z = [1.0 / (i ** s) for i in range(1, k + 1)]
    tot = sum(z)
    return [v / tot for v in z]


def _cumsum(weights):
    c = []
    acc = 0.0
    for w in weights:
        acc += w
        c.append(acc)
    return c


def categorical_sample(rng, cum):
    return bisect.bisect_left(cum, rng.random())


def rare_modes_survival(p, seeds, k=100, n=1000, generations=NGEN_RARE,
                        rare_frac=0.2, s=1.0):
    """Run the rare-modes experiment for a single p.  Returns the per-seed
    share of rare modes still present (probability > 1e-12) after `generations`
    generations.  The model starts at the true Zipf distribution."""
    w = zipf_weights(k, s)
    cum_true = _cumsum(w)
    rare = list(range(int(round(k * (1 - rare_frac))), k))
    surv = []
    for seed in seeds:
        rng = random.Random(seed)
        model = w[:]
        for _ in range(generations):
            cnt = [0] * k
            n_real = min(n, int(round(p * n)))
            n_syn = n - n_real
            cum_mod = _cumsum(model)
            for _ in range(n_real):
                cnt[categorical_sample(rng, cum_true)] += 1
            for _ in range(n_syn):
                cnt[categorical_sample(rng, cum_mod)] += 1
            model = [c / n for c in cnt]
        surv.append(sum(1 for i in rare if model[i] > 1e-12) / len(rare))
    return surv


def survival_ceiling(k=100, n=1000, rare_frac=0.2, s=1.0):
    """Expected share of rare modes in one batch of n REAL samples. Survival counts the modes of the last
    batch, so even p = 1 cannot score higher: some rare modes are simply not drawn."""
    rare = zipf_weights(k, s)[int(round(k * (1 - rare_frac))):]
    return statistics.mean(1 - (1 - w) ** n for w in rare)


def run_rare_modes(p_values, seeds, **kw):
    out = {}
    for p in p_values:
        surv = rare_modes_survival(p, seeds, **kw)
        out[p] = {
            "sim_mean": statistics.mean(surv),
            "sim_std": statistics.stdev(surv) if len(surv) > 1 else 0.0,
            "per_seed": surv,
        }
    return out


# ---------------------------------------------------------------------------
# 3. Character n-gram model



class TrigramModel:
    """Character n-gram model with fixed interpolated backoff:
        P_k(ch|h) = lam[k-1] * P_ML(ch|h, add-alpha) + (1-lam[k-1]) * P_{k-1}(ch|h')
    where h' drops the oldest character.  Order 0 is an additive-smoothed
    unigram.  Every level is a proper distribution, so the interpolated
    distribution is normalized by construction."""

    def __init__(self, alphabet, order=2, lam=(0.7, 0.6, 0.5), alpha=0.1):
        self.alphabet = sorted(alphabet)
        self.order = order
        self.L = len(self.alphabet)
        self.alpha = alpha
        pad = tuple(lam) + (0.0,) * max(0, order + 1 - len(lam))
        self.lam = pad[:order + 1]
        self.counts = [{} for _ in range(order + 1)]   # counts[k]: ctx -> {ch: c}
        self.totals = [{} for _ in range(order + 1)]   # totals[k]: ctx -> total count
        self.pad = "|" * order

    def train(self, text):
        s = self.pad + text
        for k in range(self.order + 1):
            ck = self.counts[k]
            tk = self.totals[k]
            if k == 0:
                d = ck.setdefault("", {})
                for i in range(self.order, len(s)):
                    ch = s[i]
                    d[ch] = d.get(ch, 0) + 1
                tk[""] = float(len(s) - self.order)
            else:
                for i in range(k, len(s)):
                    ctx = s[i - k:i]
                    ch = s[i]
                    d = ck.get(ctx)
                    if d is None:
                        d = {}
                        ck[ctx] = d
                    d[ch] = d.get(ch, 0) + 1
                    tk[ctx] = tk.get(ctx, 0.0) + 1.0

    def _mle(self, k, ctx, ch):
        d = self.counts[k].get(ctx)
        c = d.get(ch, 0) if d else 0
        total = self.totals[k].get(ctx, 0.0)
        return (c + self.alpha) / (total + self.alpha * self.L)

    def _prob(self, ch, ctx):
        """Interpolated probability of `ch` given suffix context `ctx`."""
        n = min(len(ctx), self.order)
        mem = [0.0] * (n + 1)
        mem[0] = self._mle(0, "", ch)
        for k in range(1, n + 1):
            h = ctx[-k:]
            pml = self._mle(k, h, ch)
            lam = self.lam[k - 1]
            mem[k] = lam * pml + (1.0 - lam) * mem[k - 1]
        return mem[n]

    def _distribution(self, ctx):
        cum = []
        acc = 0.0
        for ch in self.alphabet:
            acc += self._prob(ch, ctx)
            cum.append(acc)
        if cum and cum[-1] > 0:
            z = cum[-1]
            if abs(z - 1.0) > 1e-9:
                cum = [c / z for c in cum]
        return cum

    def generate(self, rng, length):
        ctx = self.pad
        out = []
        for _ in range(length):
            cum = self._distribution(ctx)
            r = rng.random() * cum[-1]
            idx = bisect.bisect_left(cum, r)
            idx = idx if idx < self.L else self.L - 1
            ch = self.alphabet[idx]
            out.append(ch)
            ctx = (ctx + ch)[-self.order:]
        return "".join(out)

    def cross_entropy_bits(self, text):
        s = self.pad + text
        tot = 0.0
        cnt = 0
        for i in range(self.order, len(s)):
            ctx = s[i - self.order:i]
            ch = s[i]
            p = self._prob(ch, ctx)
            tot += -math.log2(max(p, 1e-300))
            cnt += 1
        return tot / cnt if cnt else float("nan")


def distinct_share(text, n=2):
    """Distinct character n-grams per position. It falls with the length of the text, so compare equal lengths only."""
    grams = [text[i:i + n] for i in range(len(text) - n + 1)]
    return len(set(grams)) / len(grams)


def run_ngram(p_values, seeds, gens=NGEN_NGRAM, train_len=TRAIN_LEN,
              corpus=CORPUS, holdout=HOLDOUT):
    """Generation g: a NEW model is fit on (real part of corpus + synthetic text from the previous model).
    Returns per p: held-out cross-entropy at generation 0 and after `gens` generations."""
    alphabet = sorted(set(corpus) | set(holdout))
    out = {}
    for p in p_values:
        real_part = int(round(p * train_len))
        syn_part = train_len - real_part
        ce0, ce_final = [], []
        for seed in seeds:
            rng = random.Random(seed)
            m = TrigramModel(alphabet)
            m.train(corpus[:train_len])
            ce0.append(m.cross_entropy_bits(holdout))
            for _ in range(gens):
                syn = m.generate(rng, syn_part) if syn_part > 0 else ""
                m = TrigramModel(alphabet)
                m.train(corpus[:real_part] + syn)
            ce_final.append(m.cross_entropy_bits(holdout))
        out[p] = {
            "ce0_mean": statistics.mean(ce0),
            "ce_final_mean": statistics.mean(ce_final),
            "ce_final_std": statistics.stdev(ce_final) if len(ce_final) > 1 else 0.0,
            "per_seed_final": ce_final,
        }
    return out


def run_controller(seeds, gens=20, p0=0.05, target=0.45, gain=1.0,
                   train_len=TRAIN_LEN, corpus=CORPUS, holdout=HOLDOUT):
    """Adapt p each generation from the distinct-bigram share of the last synthetic text:
    p <- clamp(p + gain * (share - target), 0, 1). Fresh model each generation.

    The share RISES when the model collapses (its text turns into noise), so a share above the target must
    raise p. The scored sample always has `train_len` characters; only its first (1 - p) part is trained on."""
    alphabet = sorted(set(corpus) | set(holdout))
    ce_final, p_track, share_track = [], [], []
    for seed in seeds:
        rng = random.Random(seed)
        p = p0
        m = TrigramModel(alphabet)
        m.train(corpus[:train_len])
        ps, shares = [p], []
        for _ in range(gens):
            real_part = int(round(p * train_len))
            syn = m.generate(rng, train_len)
            share = distinct_share(syn)
            m = TrigramModel(alphabet)
            m.train(corpus[:real_part] + syn[:train_len - real_part])
            p = min(1.0, max(0.0, p + gain * (share - target)))
            ps.append(p)
            shares.append(share)
        ce_final.append(m.cross_entropy_bits(holdout))
        p_track.append(ps)
        share_track.append(shares)
    return {
        "ce_final_mean": statistics.mean(ce_final),
        "ce_final_std": statistics.stdev(ce_final) if len(ce_final) > 1 else 0.0,
        "per_seed_final": ce_final,
        "p_second_half_mean": statistics.mean(p for ps in p_track for p in ps[gens // 2:gens]),
        "p_track": p_track,
        "share_track": share_track,
    }


def main():
    import json
    import time
    from concurrent.futures import ProcessPoolExecutor
    from pathlib import Path
    t0 = time.time()
    rare_seeds = range(1001, 1021)
    ng_seeds = range(2001, 2007)
    with ProcessPoolExecutor(4) as pool:             # every run has its own seed: the order does not matter
        jobs = [pool.submit(run_controller, ng_seeds),
                pool.submit(run_ngram, [0.0], ng_seeds, gens=20), pool.submit(run_ngram, [0.5], ng_seeds, gens=20),
                *(pool.submit(run_ngram, [p], ng_seeds) for p in (0.0, 0.1, 0.5, 1.0))]
        rare = run_rare_modes([0.0, 0.05, 0.1, 0.2, 0.5, 1.0], rare_seeds)
        ctl, const0, const5, *parts = (j.result() for j in jobs)
    ng = {p: r for part in parts for p, r in part.items()}
    const = const0 | const5
    ceiling = survival_ceiling()
    for r in rare.values():
        r["of_ceiling"] = r["sim_mean"] / ceiling
    res = {"rare_ceiling": ceiling, "rare": {str(k): v for k, v in rare.items()},
           "ngram": {str(k): v for k, v in ng.items()},
           "controller": ctl, "constant_20_generations": {str(k): v for k, v in const.items()}}
    out = Path(__file__).resolve().parent / "results" / "collapse_rare_ngram.json"
    out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(f"rare ceiling={ceiling:.3f}")
    for p, r in rare.items():
        print(f"rare p={p:.2f} survival={r['sim_mean']:.3f}+-{r['sim_std']:.3f} of ceiling={r['of_ceiling']:.3f}")
    for name, runs in (("ngram", ng), ("20 generations", const)):
        for p, r in runs.items():
            print(f"{name} p={p:.2f} ce0={r['ce0_mean']:.3f} "
                  f"ce_final={r['ce_final_mean']:.3f}+-{r['ce_final_std']:.3f}")
    print(f"controller ce_final={ctl['ce_final_mean']:.3f}+-{ctl['ce_final_std']:.3f} "
          f"late p={ctl['p_second_half_mean']:.3f}")
    print(f"wrote {out} in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
