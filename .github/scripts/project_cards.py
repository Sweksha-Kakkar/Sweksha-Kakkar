"""Draw the pictures above my featured projects, for dark and light themes.

Usage: python project_cards.py <output folder>

The numbers come from each project's README. Run this again if they change.
"""

import math
import random
import sys
from pathlib import Path

from live_cards import FONT, THEMES, text

WIDTH, HEIGHT = 396, 148


def picture(label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
            f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{label}" font-family="{FONT}">'
            f'<title>{label}</title>{body}</svg>\n')


def table_talk(c):
    question = "Which 3 sub-categories made the most profit?"
    body = [f'<path d="M12 6h302a10 10 0 0 1 10 10v14a10 10 0 0 1-10 10H18l-10 8 2-8a10 10 0 0 1-8-10V16A10 10 0 0 1 12 6z" fill="{c["track"]}"/>',
            text(16, 28, question, 13, c["ink"], 500)]
    for i, (name, value) in enumerate((("Laptops", 303), ("Cycling", 230), ("Furniture", 116))):
        y, width = 78 + i * 30, 230 * value / 303
        body.append(text(2, y, name, 13, c["text"]))
        body.append(f'<path d="M78 {y - 11}h{width - 4:.1f}a4 4 0 0 1 4 4v6a4 4 0 0 1-4 4H78z" fill="{c["ink"] if i == 0 else c["open"]}"/>')
        body.append(text(86 + width, y, f"${value}k", 13, c["ink"], 600))
    return picture("A question typed in plain English, answered with a chart: Laptops $303k, Cycling $230k, Furniture $116k", "".join(body))


def live_studio(c):
    rng, body = random.Random(11), []
    # Two people taking turns: each voice is loud while the other one listens.
    for row, (name, color, turns) in enumerate((
            ("You", c["open"], ((0, 15), (40, 52))), ("Gemini", c["ink"], ((17, 38), (54, 66))))):
        middle = 42 + row * 72
        body.append(text(2, middle + 4, name, 13, c["text"]))
        for i in range(67):
            height = 1.5
            for start, end in turns:
                if start <= i <= end:
                    swell = math.sin(math.pi * (i - start + .6) / (end - start + 1.2))
                    height = 3 + 25 * swell * rng.uniform(.3, 1)
            x = 62 + i * 5
            body.append(f'<path d="M{x} {middle - height:.1f}V{middle + height:.1f}" stroke="{color}" stroke-width="2" stroke-linecap="round"/>')
    return picture("Two sound waves, you and Gemini, taking turns in a live conversation", "".join(body))


def rag(c):
    body = [text(2, 24, "Right passage found, by chunk size", 13, c["muted"])]
    for i, (size, found) in enumerate(((200, 9), (500, 12), (800, 11))):
        y = 62 + i * 36
        best = found == 12
        body.append(text(2, y, f"{size} characters", 13, c["ink"] if best else c["text"], 600 if best else 400))
        for dot in range(12):
            x = 122 + dot * 18.5
            color = c["ink"] if best else c["open"]
            fill = f'fill="{color}"' if dot < found else f'fill="none" stroke="{c["closed"]}" stroke-width="1.5"'
            body.append(f'<circle cx="{x}" cy="{y - 4.5}" r="{5.5 if dot < found else 4.75}" {fill}/>')
        body.append(text(WIDTH - 2, y, f"{found}/12", 13, c["ink"], 600, "end"))
    return picture("Test questions that found the right passage: 9 of 12 with 200 character chunks, 12 of 12 with 500, 11 of 12 with 800", "".join(body))


def machine_learning(c):
    left, right = 10, WIDTH - 10
    at = lambda percent: left + (right - left) * percent / 100
    body = [f'<circle cx="8" cy="19.5" r="4.75" fill="none" stroke="{c["open"]}" stroke-width="1.5"/>', text(20, 24, "Before", 13, c["muted"]),
            f'<circle cx="82" cy="19.5" r="5.5" fill="{c["ink"]}"/>', text(94, 24, "After balancing the training data", 13, c["muted"])]
    for i, (name, before, after) in enumerate((("Overall accuracy", 88, 85), ("Rarest group found", 0, 70))):
        y = 62 + i * 54
        line = y + 20
        body.append(text(2, y, name, 13, c["text"]))
        body.append(text(WIDTH - 2, y, f"{before}% to {after}%", 13, c["ink"], 600, "end"))
        body.append(f'<path d="M{left} {line}H{right}" stroke="{c["track"]}" stroke-width="4" stroke-linecap="round"/>')
        body.append(f'<path d="M{at(before):.1f} {line}H{at(after):.1f}" stroke="{c["open"]}" stroke-width="2"/>')
        body.append(f'<circle cx="{at(before):.1f}" cy="{line}" r="4.75" fill="{c["surface"]}" stroke="{c["open"]}" stroke-width="1.5"/>')
        body.append(f'<circle cx="{at(after):.1f}" cy="{line}" r="5.5" fill="{c["ink"]}"/>')
    return picture("After balancing the training data, overall accuracy went from 88% to 85%, and the share of the rarest group that was found went from 0% to 70%", "".join(body))


def main():
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    pictures = {"tabletalk": table_talk, "live-studio": live_studio,
                "rag-from-scratch": rag, "machine-learning": machine_learning}
    for name, draw in pictures.items():
        for theme, colors in THEMES.items():
            (folder / f"{name}-{theme}.svg").write_text(draw(colors), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
