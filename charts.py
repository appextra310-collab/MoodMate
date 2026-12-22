"""Серверт зурдаг энгийн SVG график (гадны JavaScript сангүй)."""
from html import escape
from typing import Optional, Sequence


def mood_chart(
    points: Sequence[tuple],
    baseline_mean: Optional[float] = None,
    baseline_sd: Optional[float] = None,
    width: int = 720,
    height: int = 240,
    title: str = "Сэтгэл санааны үнэлгээ",
) -> str:
    """points = [(огноо 'YYYY-MM-DD', үнэлгээ 1–5), ...]. Сонголтоор хувийн суурь түвшний бүс."""
    pad_l, pad_r, pad_t, pad_b = 34, 14, 14, 30
    inner_w, inner_h = width - pad_l - pad_r, height - pad_t - pad_b
    if not points:
        return (f'<svg class="mood-chart" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}: өгөгдөл алга">'
                f'<text x="{width / 2}" y="{height / 2}" text-anchor="middle" class="chart-empty">Өгөгдөл алга</text></svg>')

    def x(i: int) -> float:
        return pad_l + (inner_w * i / (len(points) - 1) if len(points) > 1 else inner_w / 2)

    def y(v: float) -> float:
        return pad_t + inner_h * (5.5 - v) / 5

    parts = [f'<svg class="mood-chart" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
             f"<title>{escape(title)}</title>"]
    if baseline_mean is not None and baseline_sd is not None:
        top, bottom = y(min(5.5, baseline_mean + baseline_sd)), y(max(0.5, baseline_mean - baseline_sd))
        parts.append(f'<rect class="chart-band" x="{pad_l}" y="{top:.1f}" width="{inner_w}" height="{bottom - top:.1f}"/>')
        parts.append(f'<line class="chart-baseline" x1="{pad_l}" x2="{pad_l + inner_w}" y1="{y(baseline_mean):.1f}" y2="{y(baseline_mean):.1f}"/>')
    for v in range(1, 6):
        parts.append(f'<line class="chart-grid" x1="{pad_l}" x2="{pad_l + inner_w}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                     f'<text class="chart-axis" x="{pad_l - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{v}</text>')
    path = " ".join(f"{'M' if i == 0 else 'L'}{x(i):.1f},{y(float(m)):.1f}" for i, (_, m) in enumerate(points))
    parts.append(f'<path class="chart-line" d="{path}"/>')
    for i, (d, m) in enumerate(points):
        low = " low" if float(m) <= 2 else ""
        parts.append(f'<circle class="chart-dot{low}" cx="{x(i):.1f}" cy="{y(float(m)):.1f}" r="3.5"><title>{escape(str(d))}: {m}</title></circle>')
    step = max(1, len(points) // 6)
    for i in range(0, len(points), step):
        label = str(points[i][0])[5:10]
        parts.append(f'<text class="chart-axis" x="{x(i):.1f}" y="{height - 8}" text-anchor="middle">{escape(label)}</text>')
    parts.append("</svg>")
    return "".join(parts)
