"""Season projection: a deterministic game-level Monte Carlo of the rest of the regular season.

Inputs (all local, no network, no odds): the packaged 2026 schedule with the scores played so
far, ``results/<season>/week*.json`` (which override the packaged scores), the frozen headline
probabilities of the first unplayed week from ``predictions/``, and Elo ratings read from the
published snapshots for every later week.

Every unplayed game is a binary win or loss drawn from one ``(N_SIMS, games)`` matrix, so the
playoff leverage of a game is read from the same trials that produce the team table.

Tiebreaker simplifications (also printed on the site):

* Win percentage, then head-to-head, division record (division ties) or sweep (cross-division
  ties), conference record, strength of victory and strength of schedule are applied.
* Each step is evaluated across the whole set of teams tied on the earlier steps; the procedure
  does not restart after one club of a multi-team tie is eliminated.
* Same-division teams tied for a wild card are ordered by their division order first.
* Common-games, net-points and touchdown steps are not computed. A seeded random draw (one per
  simulated season and team) stands in for them and for the final coin toss.
* Unplayed games end in a win or a loss. A tie already played counts as half a win.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ensemblitz.features.ratings import Elo, EloParams

SEED = 20260
N_SIMS = 10_000
SCHEDULE_PATH = Path(__file__).parent / "site" / "schedule_2026.json"
SEASON_GAMES = 17

DIVISIONS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "AFC East": ("AFC", "East", ("BUF", "MIA", "NE", "NYJ")),
    "AFC North": ("AFC", "North", ("BAL", "CIN", "CLE", "PIT")),
    "AFC South": ("AFC", "South", ("HOU", "IND", "JAX", "TEN")),
    "AFC West": ("AFC", "West", ("DEN", "KC", "LAC", "LV")),
    "NFC East": ("NFC", "East", ("DAL", "NYG", "PHI", "WAS")),
    "NFC North": ("NFC", "North", ("CHI", "DET", "GB", "MIN")),
    "NFC South": ("NFC", "South", ("ATL", "CAR", "NO", "TB")),
    "NFC West": ("NFC", "West", ("ARI", "LA", "SEA", "SF")),
}
TEAMS: list[str] = [t for _, _, ts in DIVISIONS.values() for t in ts]
TEAM_IX = {t: i for i, t in enumerate(TEAMS)}
DIV_OF = {t: name for name, (_, _, ts) in DIVISIONS.items() for t in ts}
CONF_OF = {t: DIVISIONS[d][0] for t, d in DIV_OF.items()}
_DIV_IDX = [np.array([TEAM_IX[t] for t in ts]) for _, _, ts in DIVISIONS.values()]
_CONF_IDX = {
    c: np.array([i for i, t in enumerate(TEAMS) if CONF_OF[t] == c]) for c in ("AFC", "NFC")
}
_SAME_DIV = np.array([[DIV_OF[a] == DIV_OF[b] for b in TEAMS] for a in TEAMS])
_SAME_CONF = np.array([[CONF_OF[a] == CONF_OF[b] for b in TEAMS] for a in TEAMS])

ELO = EloParams()


@dataclass
class Projection:
    """Result of one projection run. Probabilities are shares of ``n_sims`` simulated seasons."""

    season: int
    cutoff_week: int | None
    n_sims: int
    seed: int
    remaining_games: int
    frozen_games: int
    rating_games: int
    teams: dict[str, dict]
    leverage: list[dict] = field(default_factory=list)

    def conference(self, conf: str) -> list[dict]:
        """Teams of one conference, ordered by playoff, division and expected wins."""
        rows = [r for r in self.teams.values() if r["conference"] == conf]
        return sorted(
            rows,
            key=lambda r: (
                -r["make_playoffs_prob"],
                -r["win_division_prob"],
                -r["expected_wins"],
                r["team"],
            ),
        )


# ---------------------------------------------------------------- inputs
def load_schedule(path: Path | None = None) -> list[dict]:
    """The packaged regular-season schedule with the scores of the games already played."""
    return json.loads((path or SCHEDULE_PATH).read_text(encoding="utf-8"))["games"]


def apply_results(games: list[dict], results_dir: Path | None) -> list[dict]:
    """Overlay ``results/<season>/week*.json`` margins on the packaged scores."""
    out = [dict(g) for g in games]
    if results_dir is None or not results_dir.exists():
        return out
    by_id = {g["id"]: g for g in out}
    for p in sorted(results_dir.glob("*/week*.json")):
        for r in json.loads(p.read_text(encoding="utf-8")):
            g = by_id.get(r.get("game_id"))
            if g is None or r.get("result") is None or r.get("total") is None:
                continue
            g["home_score"] = int(round((r["total"] + r["result"]) / 2))
            g["away_score"] = int(round((r["total"] - r["result"]) / 2))
    return out


def _played(g: dict) -> bool:
    return g.get("home_score") is not None and g.get("away_score") is not None


def elo_ratings(preds: dict[tuple, dict], games: list[dict], season: int) -> dict[str, float]:
    """Latest Elo rating per team from the published snapshots, rolled forward over played games.

    Snapshots carry the rating of both teams before each game. A team takes its most recent
    rated game; if that game has been played its rating is updated with the same Elo rule the
    model uses, otherwise the pre-game rating stands. Teams never rated start at the base.
    """
    by_id = {g["id"]: g for g in games}
    latest: dict[str, tuple[int, str]] = {}
    pre: dict[str, dict[str, float]] = {}
    for (s, week), doc in sorted(preds.items()):
        if s != season:
            continue
        for pg in doc.get("games", []):
            e = (pg.get("explanation") or {}).get("elo") or {}
            g = by_id.get(pg.get("game_id"))
            if g is None or "home_rating" not in e or "away_rating" not in e:
                continue
            pre[g["id"]] = {g["home"]: float(e["home_rating"]), g["away"]: float(e["away_rating"])}
            for t in (g["home"], g["away"]):
                latest[t] = (week, g["id"])
    ratings = {t: ELO.base for t in TEAMS}
    for t, (_, gid) in latest.items():
        g = by_id[gid]
        elo = Elo(ELO)
        elo.r[g["home"]], elo.r[g["away"]] = pre[gid][g["home"]], pre[gid][g["away"]]
        if _played(g):
            elo.update(g["home"], g["away"], g["home_score"] - g["away_score"], g["neutral"])
        ratings[t] = elo.r[t]
    return ratings


def elo_home_prob(ratings: dict[str, float], home: str, away: str, neutral: bool) -> float:
    d = ratings[home] - ratings[away] + (0.0 if neutral else ELO.hfa)
    return 1.0 / (1.0 + 10 ** (-d / 400.0))


def game_probabilities(
    games: list[dict], preds: dict[tuple, dict], season: int
) -> tuple[dict[str, float], int | None, int, int]:
    """Home win probability of every unplayed game.

    The first unplayed week uses the frozen headline probability of the latest published
    snapshot. Every other game uses Elo ratings plus home-field advantage.
    Returns ``(probs, cutoff_week, frozen_count, rating_count)``.
    """
    unplayed = [g for g in games if not _played(g)]
    if not unplayed:
        return {}, None, 0, 0
    cutoff = min(g["week"] for g in unplayed)
    frozen: dict[str, float] = {}
    doc = preds.get((season, cutoff))
    if doc:
        for pg in doc.get("games", []):
            p = (pg.get("headline") or {}).get("home_win_prob")
            if p is not None:
                frozen[pg["game_id"]] = float(p)
    ratings = elo_ratings(preds, games, season)
    probs: dict[str, float] = {}
    n_frozen = 0
    for g in unplayed:
        if g["week"] == cutoff and g["id"] in frozen:
            probs[g["id"]] = frozen[g["id"]]
            n_frozen += 1
        else:
            probs[g["id"]] = elo_home_prob(ratings, g["home"], g["away"], g["neutral"])
    return probs, cutoff, n_frozen, len(unplayed) - n_frozen


# ---------------------------------------------------------------- standings
class _Season:
    """Per-trial wins matrices and the tiebreak statistics derived from them."""

    def __init__(self, W: np.ndarray, G: np.ndarray, coin: np.ndarray) -> None:
        self.W, self.G, self.coin = W, G, coin
        self.wins = W.sum(axis=2)
        pct = self.wins / SEASON_GAMES
        n = W.shape[0]
        gdiv = (G * _SAME_DIV).sum(axis=1)
        gconf = (G * _SAME_CONF).sum(axis=1)
        self.div_pct = (W * _SAME_DIV[None]).sum(axis=2) / gdiv
        self.conf_pct = (W * _SAME_CONF[None]).sum(axis=2) / gconf
        beaten = W.sum(axis=2)
        self.sov = np.einsum("nij,nj->ni", W, pct) / np.maximum(beaten, 1.0)
        self.sos = pct @ G.T / G.sum(axis=1)
        self.divrank = np.zeros((n, len(TEAMS)), dtype=np.int8)


def _rank(s: _Season, idx: np.ndarray, elig: np.ndarray, mode: str) -> np.ndarray:
    """Order of ``idx`` teams per trial, best first, eligible teams ahead of the rest.

    ``mode`` is ``"div"`` (division tiebreakers) or ``"conf"`` (wild card and seeding).
    """
    wins = s.wins[:, idx]
    m = len(idx)
    eye = np.eye(m, dtype=bool)[None]
    tied = (wins[:, :, None] == wins[:, None, :]) & elig[:, :, None] & elig[:, None, :] & ~eye
    Wm = s.W[:, idx][:, :, idx]
    Gm = s.G[np.ix_(idx, idx)][None]
    any_tied = tied.any(axis=2)
    dom = np.zeros_like(wins, dtype=bool)
    if mode == "div":
        num = (tied * Wm).sum(axis=2)
        den = (tied * Gm).sum(axis=2)
        h2h = np.where(den > 0, num / np.maximum(den, 1.0), 0.5)
        steps = [s.div_pct[:, idx], s.conf_pct[:, idx]]
    else:
        beat = (2 * Wm > Gm) & (Gm > 0)
        lost = (2 * Wm < Gm) & (Gm > 0)
        sweep_win = (~tied | beat).all(axis=2) & any_tied
        sweep_loss = (~tied | lost).all(axis=2) & any_tied
        h2h = np.where(sweep_win, 1.0, np.where(sweep_loss, 0.0, 0.5))
        rank = s.divrank[:, idx][:, :, None]
        mates = tied & _SAME_DIV[np.ix_(idx, idx)][None] & (rank.transpose(0, 2, 1) < rank)
        dom = mates.any(axis=2)
        steps = [s.conf_pct[:, idx]]
    steps += [s.sov[:, idx], s.sos[:, idx]]
    keys = [-s.coin[:, idx]]
    keys += [-x for x in reversed(steps)]
    keys += [-h2h, dom.astype(np.float32), -wins, (~elig).astype(np.float32)]
    return np.lexsort(np.stack(keys), axis=-1)


def standings(W: np.ndarray, G: np.ndarray, coin: np.ndarray) -> dict[str, np.ndarray]:
    """Playoff field per trial from a ``(trials, 32, 32)`` wins matrix.

    ``W[t, i, j]`` is the number of wins of team ``i`` over team ``j`` (a tie is half a win),
    ``G[i, j]`` the games scheduled between them. Returns boolean ``make_playoffs``,
    ``win_division`` and ``first_seed`` arrays of shape ``(trials, 32)`` and the wins.
    """
    s = _Season(W, G, coin)
    n = W.shape[0]
    rows = np.arange(n)[:, None]
    div_win = np.zeros((n, len(TEAMS)), dtype=bool)
    for idx in _DIV_IDX:
        order = _rank(s, idx, np.ones((n, len(idx)), dtype=bool), "div")
        div_win[rows, idx[order[:, :1]]] = True
        pos = np.empty_like(order)
        np.put_along_axis(pos, order, np.arange(len(idx))[None].repeat(n, axis=0), axis=1)
        s.divrank[:, idx] = pos
    playoffs = div_win.copy()
    first = np.zeros_like(div_win)
    for idx in _CONF_IDX.values():
        winners = div_win[:, idx]
        by_seed = _rank(s, idx, winners, "conf")
        first[rows, idx[by_seed[:, :1]]] = True
        wild = _rank(s, idx, ~winners, "conf")
        playoffs[rows, idx[wild[:, :3]]] = True
    return {"make_playoffs": playoffs, "win_division": div_win, "first_seed": first, "wins": s.wins}


# ---------------------------------------------------------------- simulation
def _matrices(games: list[dict]) -> tuple[np.ndarray, np.ndarray, list[dict]]:
    G = np.zeros((len(TEAMS), len(TEAMS)), dtype=np.float32)
    W0 = np.zeros_like(G)
    todo = []
    for g in games:
        h, a = TEAM_IX[g["home"]], TEAM_IX[g["away"]]
        G[h, a] += 1
        G[a, h] += 1
        if not _played(g):
            todo.append(g)
        elif g["home_score"] > g["away_score"]:
            W0[h, a] += 1
        elif g["home_score"] < g["away_score"]:
            W0[a, h] += 1
        else:
            W0[h, a] += 0.5
            W0[a, h] += 0.5
    return G, W0, todo


_CACHE: dict[str, Projection] = {}


def simulate(
    games: list[dict],
    probs: dict[str, float],
    *,
    cutoff_week: int | None = None,
    frozen_games: int = 0,
    leverage_week: int | None = None,
    n_sims: int = N_SIMS,
    seed: int = SEED,
    season: int = 2026,
) -> Projection:
    """Simulate every unplayed game ``n_sims`` times and summarise teams and leverage."""
    key = hashlib.sha256(
        json.dumps(
            [games, sorted(probs.items()), cutoff_week, leverage_week, n_sims, seed]
        ).encode()
    ).hexdigest()
    if key in _CACHE:
        return _CACHE[key]
    G, W0, todo = _matrices(games)
    k = len(todo)
    rng = np.random.default_rng(seed)
    p = np.array([probs[g["id"]] for g in todo], dtype=np.float64)
    home_win = rng.random((n_sims, k)) < p[None, :]
    coin = rng.random((n_sims, len(TEAMS))).astype(np.float32)
    mh = np.zeros((k, len(TEAMS) ** 2), dtype=np.float32)
    ma = np.zeros_like(mh)
    for j, g in enumerate(todo):
        h, a = TEAM_IX[g["home"]], TEAM_IX[g["away"]]
        mh[j, h * len(TEAMS) + a] = 1.0
        ma[j, a * len(TEAMS) + h] = 1.0
    o = home_win.astype(np.float32)
    W = W0.reshape(1, -1) + o @ mh + (1.0 - o) @ ma
    W = W.reshape(n_sims, len(TEAMS), len(TEAMS))
    res = standings(W, G, coin)
    po, dw, fs, wins = (res[x] for x in ("make_playoffs", "win_division", "first_seed", "wins"))
    record = np.zeros((len(TEAMS), 3), dtype=int)
    for g in games:
        if _played(g):
            h, a = TEAM_IX[g["home"]], TEAM_IX[g["away"]]
            if g["home_score"] == g["away_score"]:
                record[h, 2] += 1
                record[a, 2] += 1
            else:
                win, lose = (h, a) if g["home_score"] > g["away_score"] else (a, h)
                record[win, 0] += 1
                record[lose, 1] += 1
    teams = {}
    for t, i in TEAM_IX.items():
        w, lo, ti = (int(x) for x in record[i])
        teams[t] = {
            "team": t,
            "conference": CONF_OF[t],
            "division": DIV_OF[t],
            "wins": w,
            "losses": lo,
            "ties": ti,
            "record": f"{w}-{lo}-{ti}" if ti else f"{w}-{lo}",
            "make_playoffs_prob": float(po[:, i].mean()),
            "win_division_prob": float(dw[:, i].mean()),
            "first_seed_prob": float(fs[:, i].mean()),
            "expected_wins": float(wins[:, i].mean()),
        }
    lev = []
    for j, g in enumerate(todo):
        if leverage_week is None or g["week"] != leverage_week:
            continue
        lev.append(_leverage(g, home_win[:, j], po))
    proj = Projection(
        season=season,
        cutoff_week=cutoff_week,
        n_sims=n_sims,
        seed=seed,
        remaining_games=k,
        frozen_games=frozen_games,
        rating_games=k - frozen_games,
        teams=teams,
        leverage=sorted(lev, key=lambda r: (-r["combined_swing"], -r["max_swing"], r["id"])),
    )
    _CACHE[key] = proj
    return proj


def _cond(po_team: np.ndarray, mask: np.ndarray) -> float | None:
    return float(po_team[mask].mean()) if mask.any() else None


def _leverage(g: dict, home_win: np.ndarray, po: np.ndarray) -> dict:
    """Playoff-probability swing of one game, from the trials that produced the team table."""
    h, a = TEAM_IX[g["home"]], TEAM_IX[g["away"]]
    away_win = ~home_win
    side = {}
    for team, ix, won, lost in (
        (g["home"], h, home_win, away_win),
        (g["away"], a, away_win, home_win),
    ):
        w, lo = _cond(po[:, ix], won), _cond(po[:, ix], lost)
        side[team] = {
            "team": team,
            "if_win": w,
            "if_loss": lo,
            "swing": 0.0 if w is None or lo is None else abs(w - lo),
        }
    sh, sa = side[g["home"]], side[g["away"]]
    return {
        "id": g["id"],
        "week": g["week"],
        "home": g["home"],
        "away": g["away"],
        "home_side": sh,
        "away_side": sa,
        "max_swing": max(sh["swing"], sa["swing"]),
        "combined_swing": sh["swing"] + sa["swing"],
        "top_team": g["home"] if sh["swing"] >= sa["swing"] else g["away"],
    }


def build_projection(root: Path, preds: dict[tuple, dict], season: int = 2026) -> Projection:
    """The projection the site publishes: locked results, frozen next week, Elo afterwards."""
    games = apply_results(load_schedule(), root / "results")
    probs, cutoff, n_frozen, _ = game_probabilities(games, preds, season)
    return simulate(
        games,
        probs,
        cutoff_week=cutoff,
        frozen_games=n_frozen,
        leverage_week=cutoff,
        season=season,
    )
