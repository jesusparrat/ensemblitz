"""Server-side SVG charts. Styling lives in style.css (classes), so there is no chart library."""

from __future__ import annotations

import math

import numpy as np

W, H = 540, 208
PAD_L, PAD_R, PAD_T, PAD_B = 10, 10, 28, 44
SHAP_ROUNDING_TOL = 0.005


def _svg(body: str, h: int = H, label: str = "") -> str:
    return (
        f'<svg class="chart" viewBox="0 0 {W} {h}" role="img" aria-label="{label}" '
        f'preserveAspectRatio="xMidYMid meet">{body}</svg>'
    )


def histogram(
    values: np.ndarray,
    lo: int,
    hi: int,
    pick_side: str | None,
    marker: float | None,
    marker_label: str,
    left_label: str,
    right_label: str,
    label: str,
    split: float | None = 0.0,
) -> str:
    """Probability histogram of integer outcomes in [lo, hi].

    ``split``: bars right of it are the "home" side. ``pick_side`` ('home'/'away'/None)
    decides which side gets the accent colour.
    """
    v = np.clip(values, lo, hi)
    bins = np.arange(lo, hi + 1)
    counts = np.array([(v == b).sum() for b in bins], float) / len(values)
    top = max(counts.max(), 1e-9)
    n = len(bins)
    bw = (W - PAD_L - PAD_R) / n
    base = H - PAD_B
    ph = base - PAD_T
    out = []
    for i, (b, c) in enumerate(zip(bins, counts, strict=True)):
        x = PAD_L + i * bw
        bh = ph * c / top
        side = None if split is None else ("home" if b > split else "away" if b < split else None)
        cls = "bar-pick" if side and side == pick_side else "bar-other"
        out.append(
            f'<rect class="{cls}" x="{x + 0.5:.1f}" y="{base - bh:.1f}" '
            f'width="{max(bw - 1, 1):.1f}" height="{bh:.1f}"/>'
        )
    out.append(f'<line class="axis" x1="{PAD_L}" x2="{W - PAD_R}" y1="{base}" y2="{base}"/>')
    # ticks every 10 (margin) or 10 (total)
    step = 10
    for t in range((lo // step) * step, hi + 1, step):
        if t < lo:
            continue
        x = PAD_L + (t - lo + 0.5) * bw
        out.append(f'<line class="tick" x1="{x:.1f}" x2="{x:.1f}" y1="{base}" y2="{base + 4}"/>')
        out.append(
            f'<text class="axis-label" x="{x:.1f}" y="{base + 18}" text-anchor="middle">{t}</text>'
        )
    if marker is not None and lo <= marker <= hi:
        x = PAD_L + (marker - lo + 0.5) * bw
        out.append(f'<line class="marker" x1="{x:.1f}" x2="{x:.1f}" y1="{PAD_T - 6}" y2="{base}"/>')
        anchor = "end" if x > W * 0.7 else "start"
        dx = -4 if anchor == "end" else 4
        out.append(
            f'<text class="marker-label" x="{x + dx:.1f}" y="{PAD_T - 8}" '
            f'text-anchor="{anchor}">{marker_label}</text>'
        )
    if left_label:
        out.append(f'<text class="side-label" x="{PAD_L}" y="{H - 4}">{left_label}</text>')
    if right_label:
        out.append(
            f'<text class="side-label" x="{W - PAD_R}" y="{H - 4}" text-anchor="end">'
            f"{right_label}</text>"
        )
    return _svg("".join(out), label=label)


def calibration(points: list[dict], x_label: str, y_label: str, aria: str) -> str:
    """Reliability diagram: predicted vs observed frequency, dot area ~ games in the bin."""
    size = 320
    pad = 42
    s = size - 2 * pad
    out = [f'<rect class="plot-bg" x="{pad}" y="{pad}" width="{s}" height="{s}"/>']
    for t in (0, 0.25, 0.5, 0.75, 1):
        x = pad + t * s
        y = pad + (1 - t) * s
        out.append(f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="{pad}" y2="{pad + s}"/>')
        out.append(f'<line class="grid" x1="{pad}" x2="{pad + s}" y1="{y:.1f}" y2="{y:.1f}"/>')
        out.append(
            f'<text class="axis-label" x="{x:.1f}" y="{pad + s + 18}" text-anchor="middle">'
            f"{int(t * 100)}</text>"
        )
        out.append(
            f'<text class="axis-label" x="{pad - 8}" y="{y + 4:.1f}" text-anchor="end">'
            f"{int(t * 100)}</text>"
        )
    out.append(f'<line class="diag" x1="{pad}" y1="{pad + s}" x2="{pad + s}" y2="{pad}"/>')
    nmax = max(p["n"] for p in points)
    pts = " ".join(f"{pad + p['pred'] * s:.1f},{pad + (1 - p['actual']) * s:.1f}" for p in points)
    out.append(f'<polyline class="calib-line" points="{pts}"/>')
    for p in points:
        r = 2.5 + 5.5 * np.sqrt(p["n"] / nmax)
        out.append(
            f'<circle class="calib-dot" cx="{pad + p["pred"] * s:.1f}" '
            f'cy="{pad + (1 - p["actual"]) * s:.1f}" r="{r:.1f}"/>'
        )
    out.append(
        f'<text class="side-label" x="{pad + s / 2}" y="{size - 4}" text-anchor="middle">'
        f"{x_label}</text>"
    )
    out.append(
        f'<text class="side-label" x="13" y="{pad + s / 2}" text-anchor="middle" '
        f'transform="rotate(-90 13 {pad + s / 2})">{y_label}</text>'
    )
    return (
        f'<svg class="chart chart-square" viewBox="0 0 {size} {size}" role="img" '
        f'aria-label="{aria}">{"".join(out)}</svg>'
    )


def running_lines(series: dict[str, list[float]], label: str) -> str:
    """Cumulative accuracy lines (values in 0..1). First series is drawn in the accent."""
    n = max(len(v) for v in series.values())
    h = 200
    base = h - PAD_B
    top = PAD_T
    out = []
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = top + (1 - t) * (base - top)
        out.append(
            f'<line class="grid" x1="{PAD_L + 24}" x2="{W - PAD_R}" y1="{y:.1f}" y2="{y:.1f}"/>'
        )
        out.append(
            f'<text class="axis-label" x="{PAD_L + 18}" y="{y + 4:.1f}" text-anchor="end">'
            f"{int(t * 100)}</text>"
        )
    for k, (name, vals) in enumerate(series.items()):
        pts = []
        for i, v in enumerate(vals):
            x = PAD_L + 24 + (W - PAD_R - PAD_L - 24) * (i / max(n - 1, 1))
            y = top + (1 - v) * (base - top)
            pts.append(f"{x:.1f},{y:.1f}")
        out.append(f'<polyline class="line-{k}" points="{" ".join(pts)}"/>')
        out.append(
            f'<text class="side-label" x="{PAD_L + 30 + k * 165}" y="{h - 6}">'
            f'<tspan class="legend-{k}">&#9632;</tspan> {name}</text>'
        )
    return _svg("".join(out), h=h, label=label)


def binned_counts(values: np.ndarray, lo: int, hi: int, width: int = 1) -> dict:
    """Integer histogram ready to store on ``headline.distribution.histogram``.

    Values are clipped into ``[lo, hi]`` the same way ``histogram`` does, so a
    chart rebuilt from the counts matches one drawn from the raw draws.
    """
    v = np.clip(np.rint(np.asarray(values, float)), lo, hi)
    bins = np.arange(lo, hi + 1, width)
    counts = [
        int((v == b).sum()) if width == 1 else int(((v >= b) & (v < b + width)).sum()) for b in bins
    ]
    if width > 1:
        # the last bin is inclusive of hi
        pass
    return {"lo": lo, "width": width, "counts": counts}


def histogram_from_counts(
    counts: dict,
    pick_side: str | None,
    marker: float | None,
    marker_label: str,
    left_label: str,
    right_label: str,
    label: str,
    split: float | None = 0.0,
) -> str:
    """Draw the same SVG as ``histogram``, from a stored ``{lo, width, counts}`` block."""
    lo = int(counts["lo"])
    width = int(counts["width"])
    raw = np.asarray(counts["counts"], float)
    n = len(raw)
    if n == 0:
        return ""
    # Expand counts into a virtual sample so the existing routine can draw them,
    # including the same normalisation (counts / total).
    total = raw.sum()
    if total <= 0:
        return ""
    values = np.repeat(lo + width * np.arange(n), raw.astype(int))
    if width == 1:
        return histogram(
            values,
            lo,
            lo + n - 1,
            pick_side,
            marker,
            marker_label,
            left_label,
            right_label,
            label,
            split,
        )
    # For width != 1, go through histogram with a lo/hi that matches the bins.
    hi = lo + width * (n - 1)
    return histogram(
        values, lo, hi, pick_side, marker, marker_label, left_label, right_label, label, split
    )


def _finite_float(v: object) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _norm_zero(v: float) -> float:
    return 0.0 if abs(v) < 0.0005 else v


def _shown_pct(x: float) -> int:
    """Same whole-percent rounding the week cards print (``build.shown_pct``)."""
    return int(f"{x * 100:.0f}")


def week_radar(games: list[dict]) -> list[dict] | None:
    """Home-win dumbbell rows, largest model-versus-market gap first.

    ``p_win`` / ``mkt_win`` on the week cards are favourite probabilities. The radar
    plots the matching home probabilities so every dot sits on a 0-100 home-win axis.
    The printed gap is the subtraction of those two printed home percentages.
    """
    rows: list[dict] = []
    for g in games:
        p_home = _finite_float(g.get("p_home"))
        mkt_home = _finite_float(g.get("mkt_home"))
        if p_home is None or mkt_home is None:
            continue
        model_pct = _shown_pct(p_home)
        mkt_pct = _shown_pct(mkt_home)
        model_x = float(model_pct)
        mkt_x = float(mkt_pct)
        rows.append(
            {
                "id": g["id"],
                "home": g["home"],
                "away": g["away"],
                "p_home": p_home,
                "mkt_home": mkt_home,
                "model_pct": model_pct,
                "mkt_pct": mkt_pct,
                "home_gap": model_pct - mkt_pct,
                "diff": g.get("diff"),
                "flag": bool(g.get("flag")),
                "kick": g.get("kick"),
                "final": g.get("final"),
                "model_x": model_x,
                "mkt_x": mkt_x,
                "link_x": min(mkt_x, model_x),
                "link_w": abs(model_x - mkt_x),
            }
        )
    if not rows:
        return None
    rows.sort(key=lambda r: (-abs(r["home_gap"]), r["id"]))
    return rows


def shap_waterfall(shap: dict | None) -> dict | None:
    """Cumulative LightGBM margin steps: base, groups by |contribution|, prediction."""
    if not isinstance(shap, dict):
        return None
    base = _finite_float(shap.get("base_margin"))
    pred = _finite_float(shap.get("pred_margin"))
    if base is None or pred is None:
        return None
    groups = shap.get("groups")
    if not isinstance(groups, dict) or not groups:
        return None
    parsed: list[tuple[str, float]] = []
    for k, v in groups.items():
        fv = _finite_float(v)
        if fv is None:
            return None
        parsed.append((str(k), fv))
    ordered = sorted(parsed, key=lambda kv: (-abs(kv[1]), kv[0]))
    steps: list[dict] = [
        {"kind": "base", "key": "base", "start": 0.0, "delta": _norm_zero(base), "end": base},
    ]
    cum = base
    for key, delta in ordered:
        nxt = cum + delta
        steps.append(
            {
                "kind": "group",
                "key": key,
                "start": cum,
                "delta": _norm_zero(delta),
                "end": _norm_zero(nxt),
            }
        )
        cum = nxt
    residue = pred - cum
    if abs(residue) > SHAP_ROUNDING_TOL:
        return None
    if abs(residue) >= 0.0005:
        steps.append(
            {
                "kind": "round",
                "key": "round",
                "start": cum,
                "delta": _norm_zero(residue),
                "end": _norm_zero(pred),
            }
        )
        cum = pred
    steps.append(
        {
            "kind": "pred",
            "key": "pred",
            "start": 0.0,
            "delta": _norm_zero(pred),
            "end": _norm_zero(pred),
        }
    )
    vals = [0.0]
    for step in steps:
        vals.extend((step["start"], step["end"]))
    lo, hi = min(vals), max(vals)
    pad = max(0.4, 0.08 * ((hi - lo) or 1.0))
    lo, hi = lo - pad, hi + pad
    span = hi - lo or 1.0

    def xpos(v: float) -> float:
        return 100.0 * (v - lo) / span

    for step in steps:
        x0, x1 = xpos(step["start"]), xpos(step["end"])
        step["x"] = min(x0, x1)
        step["w"] = abs(x1 - x0)
        step["x_end"] = x1
        step["positive"] = step["delta"] >= 0
    return {
        "steps": steps,
        "base_margin": _norm_zero(base),
        "pred_margin": _norm_zero(pred),
        "group_sum": _norm_zero(base + sum(delta for _, delta in ordered)),
        "residue": _norm_zero(residue),
        "zero_x": xpos(0.0),
        "lo": lo,
        "hi": hi,
    }


def stack_blend(stack: dict | None, headline_margin: float | None = None) -> dict | None:
    """Margin weights and contributions for the no-market stack that builds the headline."""
    if not isinstance(stack, dict):
        return None
    comps = stack.get("components") or []
    weights = stack.get("margin_weights") or []
    contribs = stack.get("margin_contributions") or {}
    if not comps or len(weights) != len(comps) or not isinstance(contribs, dict):
        return None
    prob_bias = stack.get("prob_bias")
    if prob_bias is not None:
        prob_bias = _finite_float(prob_bias)
        if prob_bias is None:
            return None
    hl_margin: float | None = None
    if headline_margin is not None:
        hl_margin = _finite_float(headline_margin)
        if hl_margin is None:
            return None
    rows = []
    raw_sum = 0.0
    for i, key in enumerate(comps):
        if key not in contribs:
            return None
        weight = _finite_float(weights[i])
        contrib = _finite_float(contribs[key])
        if weight is None or contrib is None:
            return None
        raw_sum += contrib
        norm_contrib = _norm_zero(contrib)
        rows.append(
            {
                "key": str(key),
                "weight": _norm_zero(weight),
                "contrib": norm_contrib,
                "positive": norm_contrib >= 0,
            }
        )
    total = _norm_zero(raw_sum)
    peak = max((abs(r["contrib"]) for r in rows), default=0.0) or 1.0
    for row in rows:
        row["bar_pct"] = min(50.0, 50.0 * abs(row["contrib"]) / peak)
    headline_gap = None
    if hl_margin is not None:
        headline_gap = _norm_zero(hl_margin - raw_sum)
    return {
        "rows": rows,
        "sum": total,
        "prob_bias": prob_bias,
        "headline_margin": hl_margin,
        "headline_gap": headline_gap,
    }
