"""Plot prior and tuned worst-route savings from Q4 search tables."""

from pathlib import Path
import sys

from common_path_benefit import read_rows


def main(directory, level_sweep=False, joint_sweep=False, reserve_refine=False):
    reference_name = ("level-sweep-best.csv" if joint_sweep else "energy-tune-best.csv"
                      if level_sweep else "energy-rank-best-across-routes.csv")
    tuned_name = "joint-tune-best.csv" if joint_sweep else "level-sweep-best.csv" if level_sweep else "energy-tune-best.csv"
    if reserve_refine:
        reference_name, tuned_name = "joint-tune-best.csv", "reserve-refine-best.csv"
    reference = read_rows(directory / reference_name)
    tuned = read_rows(directory / tuned_name)
    pairs = [{(r["person"], r["location"]): float(r["worst_saving_pct"]) for r in rows}
             for rows in (reference, tuned)]
    scale = 260 / max(abs(value) for scores in pairs for value in scores.values())
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="820" height="400">',
           '<rect width="820" height="400" fill="white"/>',
           '<g font-family="sans-serif" font-size="15" fill="#223044">',
           '<text x="30" y="32" font-size="21">Worst-route metabolic savings (%)</text>',
           '<text x="30" y="58">Fixed checkpoints, 10% reserve · prior gray · tuned blue</text>',
           '<path d="M450 75v285" stroke="#6d7784"/>']
    for index, key in enumerate(pairs[1]):
        y = 88 + 67 * index
        svg.append(f'<text x="22" y="{y+23}">{key[0].capitalize()} · {key[1]}</text>')
        for i, color in enumerate(("#9ba8b6", "#264876")):
            value = pairs[i][key]
            endpoint = 450 + value * scale
            row_y = y + 21 * i
            svg.append(f'<rect x="{min(450, endpoint)}" y="{row_y}" width="{abs(endpoint-450)}" height="15" fill="{color}"/>')
            anchor = "start" if value >= 0 else "end"
            label_x = endpoint + (6 if value >= 0 else -6)
            svg.append(f'<text x="{label_x}" y="{row_y+13}" text-anchor="{anchor}">{value:+.2f}</text>')
    svg.append("</g></svg>")
    name = ("joint-tune-comparison.svg" if joint_sweep else "level-sweep-comparison.svg"
            if level_sweep else "energy-tune-comparison.svg")
    if reserve_refine:
        name = "reserve-refine-comparison.svg"
    (directory / name).write_text("\n".join(svg), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), level_sweep="--level-sweep" in sys.argv[2:],
         joint_sweep="--joint-sweep" in sys.argv[2:], reserve_refine="--reserve-refine" in sys.argv[2:])
