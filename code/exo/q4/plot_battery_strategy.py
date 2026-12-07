"""Plot the expanded battery grid using its exported route and Pareto tables."""

from collections import defaultdict
from pathlib import Path
import sys

from common_path_benefit import read_rows


def main(directory, diagnostic=False, boundary=False):
    stem = "battery-strategy-boundary" if boundary else "battery-strategy-expanded"
    points = defaultdict(list)
    for row in read_rows(directory / f"{stem}-evaluations.csv"):
        if float(row["dt_s"]) == .5:
            points[float(row["mass_kg"]), row["variant"]].append(row)
    pairs = [
        (min(float(r["first_limit_ascent_m"]) for r in rows),
         min(float(r["total_saving_pct"]) for r in rows), mass, strategy)
        for (mass, strategy), rows in points.items()
        if len(rows) == 2 and all(r["checkpoint_gate"] == "pass" for r in rows)
    ]
    front = {(float(r["mass_kg"]), r["strategy"])
             for r in read_rows(directory / f"{stem}-pareto.csv")}
    xmin, xmax = min(row[0] for row in pairs), max(row[0] for row in pairs)
    ymin, ymax = min(row[1] for row in pairs), max(row[1] for row in pairs)
    xspan, yspan = max(xmax-xmin, 1.), max(ymax-ymin, .01)
    height = 760 if diagnostic else 410
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="770" height="{height}" viewBox="0 0 770 {height}">',
           f'<rect width="770" height="{height}" fill="white"/>',
           '<g font-family="sans-serif" fill="#203347">',
           '<text x="72" y="28" font-size="20">Battery and assistance trade-off</text>',
           f'<text x="72" y="49" font-size="12">Tourist waist · {len(pairs)} of {len(points)} combinations pass both checkpoints · joint evidence pending</text>',
           '<path d="M72 69V330H702" fill="none" stroke="#334b60"/>']
    for i in range(5):
        x, y = 92+145*i, 310-55*i
        svg.append(f'<path d="M72 {y}H702 M{x} 69V330" stroke="#dbe4ec"/>')
        svg.append(f'<text x="{x}" y="348" text-anchor="middle" font-size="11">{xmin+xspan*i/4:.0f}</text>')
        svg.append(f'<text x="66" y="{y+3}" text-anchor="end" font-size="11">{ymin+yspan*i/4:.2f}</text>')
    for height, saving, mass, strategy in pairs:
        x = 92+580*(height-xmin)/xspan
        y = 310-220*(saving-ymin)/yspan
        color, radius = ("#bc582d", 5) if (mass, strategy) in front else ("#2f6a95", 3.5)
        svg.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{color}">'
                   f'<title>{mass:g} kg, {strategy}, {height:.1f} m, {saving:.4f}%</title></circle>')
    svg.extend(['<text x="385" y="372" text-anchor="middle" font-size="12">Minimum first-limit ascent (m)</text>',
                '<text x="16" y="199" transform="rotate(-90 16 199)" text-anchor="middle" font-size="12">Minimum metabolic savings (%)</text>',
                '<text x="72" y="394" font-size="12" fill="#bc582d">Orange: nondominated among checkpoint-feasible combinations</text>',
                ])
    if diagnostic:
        plot_all_ascent(svg, points)
    svg.append('</g></svg>')
    suffix = "diagnostic" if diagnostic else "pareto"
    with (directory / f"{stem}-{suffix}.svg").open("x", encoding="utf-8") as file:
        file.write("\n".join(svg))


def plot_all_ascent(svg, points):
    masses = sorted({mass for mass, _ in points})
    mass_min, mass_max = masses[0], masses[-1]
    x_scale = 580 / (mass_max-mass_min)
    minima = [min(float(row["first_limit_ascent_m"]) for row in rows) for rows in points.values()]
    bottom = int(min(minima) // 250) * 250
    top = (int(max(minima) // 250) + 1) * 250
    y_scale = 200 / (top-bottom)
    svg.extend([
        f'<text x="72" y="432" font-size="18">All {len(points)} combinations by battery mass</text>',
        '<text x="72" y="453" font-size="12">Open marks: at least one checkpoint failed · overlapping marks share coordinates</text>',
        '<path d="M72 470V690H702" fill="none" stroke="#334b60"/>',
    ])
    for kg in (masses if mass_max-mass_min < 1 else (1, 2, 3, 4)):
        x = 92 + (kg-mass_min)*x_scale
        svg.append(f'<text x="{x}" y="709" text-anchor="middle" font-size="11">{kg:g}</text>')
    for value in range(bottom, top+1, max(250, (top-bottom)//5//250*250)):
        y = 690 - (value-bottom)*y_scale
        svg.append(f'<path d="M72 {y}H702" stroke="#dbe4ec"/>')
        svg.append(f'<text x="66" y="{y+3}" text-anchor="end" font-size="11">{value}</text>')
    for (mass, strategy), rows in points.items():
        limiting = min(rows, key=lambda row: float(row["first_limit_ascent_m"]))
        value = float(limiting["first_limit_ascent_m"])
        passed = all(row["checkpoint_gate"] == "pass" for row in rows)
        color = "#2f6a95" if passed else "#7a4456"
        fill = color if passed else "white"
        x, y = 92 + (mass-mass_min)*x_scale, 690-(value-bottom)*y_scale
        svg.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{fill}" stroke="{color}">'
                   f'<title>{mass:g} kg, {strategy}, {value:.1f} m, '
                   f'{limiting["terrain"]}: {limiting["route_stop_reason"]}</title></circle>')
    svg.extend(['<text x="385" y="739" text-anchor="middle" font-size="12">Battery mass (kg)</text>',
                '<text x="16" y="580" transform="rotate(-90 16 580)" text-anchor="middle" font-size="12">Minimum first-limit ascent (m)</text>'])


if __name__ == "__main__":
    main(Path(sys.argv[1]), diagnostic="--diagnostic" in sys.argv[2:],
         boundary="--boundary-grid" in sys.argv[2:])
