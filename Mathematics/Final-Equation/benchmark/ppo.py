"""PPO on ProjectMDP. Training may use an ablated environment; scoring always uses the published potential."""
from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn
from torch.distributions import Categorical

from env import ProjectMDP

NUM_ACTIONS = len(ProjectMDP.ACTION_NAMES)
OBS_DIM = 8


def _trunk(hidden: int) -> list[nn.Module]:
    return [nn.Linear(OBS_DIM, hidden), nn.Tanh(), nn.Linear(hidden, hidden), nn.Tanh()]


class ActorCritic(nn.Module):
    """Two separate 2x64 tanh networks, or one shared trunk with two heads (ablation of §5.3)."""

    def __init__(self, shared: bool = False, hidden: int = 64):
        super().__init__()
        self.shared = shared
        self.pi_trunk = nn.Sequential(*_trunk(hidden))
        self.v_trunk = self.pi_trunk if shared else nn.Sequential(*_trunk(hidden))
        self.pi_head = nn.Linear(hidden, NUM_ACTIONS)
        self.v_head = nn.Linear(hidden, 1)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        h = self.pi_trunk(x)
        hv = h if self.shared else self.v_trunk(x)
        return self.pi_head(h), self.v_head(hv).squeeze(-1)


class ScoredEpisodes:
    """n complete episodes in lockstep. Rewards come from the (possibly ablated) training environment,
    Φ and Δ²Φ from the published potential, so all rows of the table share one scale."""

    def __init__(self, n: int, env_kw: dict):
        self.envs = [ProjectMDP(**env_kw) for _ in range(n)]
        self.judge = ProjectMDP()
        self.horizon = self.envs[0].horizon

    def run(self, choose):
        """choose(obs[n, 8]) -> (actions[n], extras); returns per-step records and final scores."""
        obs = np.stack([e.reset() for e in self.envs])
        n = len(self.envs)
        phi = np.full(n, self.judge.potential(self.envs[0].s))
        d_phi, peak = np.zeros(n), np.full(n, -np.inf)
        steps = []
        for _ in range(self.horizon):
            act, extras = choose(obs)
            nxt, rew = np.empty_like(obs), np.empty(n, dtype=np.float32)
            for i, e in enumerate(self.envs):
                nxt[i], rew[i], _, _ = e.step(int(act[i]))
            new = np.array([self.judge.potential(e.s) for e in self.envs])
            peak = np.maximum(peak, (new - phi) - d_phi)
            phi, d_phi = new, new - phi
            steps.append((obs, act, rew, extras))
            obs = nxt
        return steps, phi, peak, np.stack([e.s for e in self.envs])


def train_ppo_seed(
    seed: int,
    accel_lambda: float = 0.5,
    horizon: int = 30,
    clip_max: float | None = 1e6,
    zero_B: bool = False,
    debt_cliff_kappa: float = 0.25,
    shared_backbone: bool = False,
    entropy_anneal: bool = True,
    total_steps: int = 60_000,
    batch_steps: int = 600,
    epochs: int = 6,
    minibatch_size: int = 120,
    lr: float = 3e-4,
    gamma: float = 0.99,
    gae_lambda: float = 0.95,
    clip_eps: float = 0.2,
    vf_coef: float = 0.5,
    ent_start: float = 0.05,
    ent_end: float = 0.002,
) -> dict:
    """Train one seed on a fixed budget of environment steps, then evaluate argmax and 100 sampled episodes."""
    assert batch_steps % horizon == 0, "a batch holds complete episodes only"
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    env_kw = dict(horizon=horizon, accel_lambda=accel_lambda, clip_max=clip_max,
                  zero_B=zero_B, debt_cliff_kappa=debt_cliff_kappa)
    model = ActorCritic(shared_backbone)
    opt = torch.optim.Adam(model.parameters(), lr=lr)

    def sample(obs):
        with torch.no_grad():
            logits, val = model(torch.from_numpy(obs))
            dist = Categorical(logits=logits)
            act = dist.sample()
            return act.numpy(), (dist.log_prob(act).numpy(), val.numpy())

    def argmax(obs):
        with torch.no_grad():
            return model(torch.from_numpy(obs))[0].argmax(-1).numpy(), None

    episodes = ScoredEpisodes(batch_steps // horizon, env_kw)
    n_updates = total_steps // batch_steps
    best_train_phi = -np.inf
    for upd in range(n_updates):
        frac = upd / max(1, n_updates - 1)
        ent_coef = ent_start + frac * (ent_end - ent_start) if entropy_anneal else ent_start
        steps, phi, _, _ = episodes.run(sample)
        best_train_phi = max(best_train_phi, phi.max())

        obs = np.stack([s[0] for s in steps])
        act = np.stack([s[1] for s in steps])
        rew = np.stack([s[2] for s in steps])
        logp = np.stack([s[3][0] for s in steps])
        val = np.stack([s[3][1] for s in steps])
        adv = np.zeros_like(rew)
        last = np.zeros(rew.shape[1], dtype=np.float32)
        for t in reversed(range(horizon)):  # episodes end inside the batch: no bootstrap value
            next_val = val[t + 1] if t + 1 < horizon else 0.0
            last = rew[t] + gamma * next_val - val[t] + gamma * gae_lambda * last
            adv[t] = last
        ret = torch.from_numpy((adv + val).reshape(-1))
        adv_t = torch.from_numpy(((adv - adv.mean()) / (adv.std() + 1e-8)).reshape(-1))
        obs_t = torch.from_numpy(obs.reshape(-1, OBS_DIM))
        act_t = torch.from_numpy(act.reshape(-1))
        logp_t = torch.from_numpy(logp.reshape(-1))

        for _ in range(epochs):
            for mb in np.array_split(rng.permutation(batch_steps), batch_steps // minibatch_size):
                mb = torch.from_numpy(mb)
                logits, values = model(obs_t[mb])
                dist = Categorical(logits=logits)
                ratio = torch.exp(dist.log_prob(act_t[mb]) - logp_t[mb])
                a = adv_t[mb]
                policy_loss = -torch.min(ratio * a, ratio.clamp(1 - clip_eps, 1 + clip_eps) * a).mean()
                value_loss = 0.5 * ((values - ret[mb]) ** 2).mean()
                loss = policy_loss + vf_coef * value_loss - ent_coef * dist.entropy().mean()
                opt.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                opt.step()

    steps, phi, peak, state = ScoredEpisodes(1, env_kw).run(argmax)
    _, sampled, _, _ = ScoredEpisodes(100, env_kw).run(sample)
    return {
        "argmax_phi": float(phi[0]),
        "sampled_phi_mean": float(sampled.mean()),
        "sampled_phi_median": float(np.median(sampled)),
        "best_train_phi": float(best_train_phi),
        "peak_accel": float(peak[0]),
        **{k: float(v) for k, v in zip(("cap", "res", "qual", "vel", "reach", "debt"), state[0])},
        "actions": "".join(str(int(s[1][0])) for s in steps),
    }


def random_search_seed(seed: int, horizon: int = 30, clip_max: float | None = 1e6, total_steps: int = 60_000) -> dict:
    """Best of uniformly random episodes on the same step budget as PPO."""
    rng = np.random.default_rng(seed)
    n = total_steps // horizon
    _, phi, _, state = ScoredEpisodes(n, dict(horizon=horizon, clip_max=clip_max)).run(
        lambda obs: (rng.integers(0, NUM_ACTIONS, size=n), None))
    i = int(phi.argmax())
    return {"best_train_phi": float(phi[i]),
            **{k: float(v) for k, v in zip(("cap", "res", "qual", "vel", "reach", "debt"), state[i])}}
