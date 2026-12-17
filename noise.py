"""Text noise injection utilities and CLI (standard library only)."""

from __future__ import annotations

import argparse
from pathlib import Path
import random
import re

KEYBOARD_NEIGHBORS: dict[str, str] = {
    "a": "qwsz", "b": "vghn", "c": "xdfv", "d": "serfcx", "e": "wsdr",
    "f": "drtgvc", "g": "ftyhbv", "h": "gyujnb", "i": "ujko", "j": "huikmn",
    "k": "jiolm", "l": "kop", "m": "njk", "n": "bhjm", "o": "iklp",
    "p": "ol", "q": "wa", "r": "edft", "s": "awedxz", "t": "rfgy",
    "u": "yhji", "v": "cfgb", "w": "qase", "x": "zsdc", "y": "tghu",
    "z": "asx",
}

UNRELATED_WORDS: tuple[str, ...] = (
    "banana", "spaceship", "violin", "pineapple", "submarine", "kangaroo",
    "glacier", "umbrella", "volcano", "pancake", "lighthouse", "telescope",
    "penguin", "cinnamon", "carousel", "accordion", "flamingo", "waterfall",
    "broccoli", "trampoline", "crocodile", "chandelier", "blueberry", "compass",
    "hedgehog", "tambourine", "avocado", "saxophone", "waterfall", "marshmallow",
    "cactus", "windmill", "platypus", "espresso", "butterfly", "labyrinth",
)


def _replace_with_neighbor(ch: str, rng: random.Random) -> str:
    """Replace an ASCII letter with a random QWERTY neighbor, preserving case."""
    neighbors = KEYBOARD_NEIGHBORS.get(ch.lower())
    if not neighbors:
        return ch
    replacement = rng.choice(neighbors)
    return replacement.upper() if ch.isupper() else replacement


def char_noise(text: str, level: float, seed: int) -> str:
    """Apply character-level noise (neighbor replace, delete, or swap) to letters."""
    if level <= 0.0:
        return text
    level = min(level, 1.0)
    rng = random.Random(seed)
    chars = list(text)
    letter_indices = [i for i, ch in enumerate(chars) if ch.lower() in KEYBOARD_NEIGHBORS]
    if not letter_indices:
        return text

    count = round(len(letter_indices) * level)
    selected = sorted(rng.sample(letter_indices, count), reverse=True)
    for idx in selected:
        op = rng.choice(("replace", "delete", "swap"))
        if op == "delete":
            chars.pop(idx)
        elif op == "swap" and idx + 1 < len(chars) and chars[idx + 1].isalpha():
            chars[idx], chars[idx + 1] = chars[idx + 1], chars[idx]
        else:
            chars[idx] = _replace_with_neighbor(chars[idx], rng)
    return "".join(chars)


def _match_case(template: str, word: str) -> str:
    """Match simple uppercase or titlecase from template onto replacement word."""
    if template.isupper() and len(template) > 1:
        return word.upper()
    if template[0].isupper():
        return word.capitalize()
    return word


def word_noise(text: str, level: float, seed: int) -> str:
    """Replace a fraction of words with random unrelated English words."""
    if level <= 0.0:
        return text
    level = min(level, 1.0)
    rng = random.Random(seed)
    matches = list(re.finditer(r"[A-Za-z]+", text))
    if not matches:
        return text

    count = round(len(matches) * level)
    chosen = set(rng.sample(range(len(matches)), count))
    parts: list[str] = []
    last_end = 0
    for idx, match in enumerate(matches):
        parts.append(text[last_end:match.start()])
        if idx in chosen:
            parts.append(_match_case(match.group(0), rng.choice(UNRELATED_WORDS)))
        else:
            parts.append(match.group(0))
        last_end = match.end()
    parts.append(text[last_end:])
    return "".join(parts)


def main() -> None:
    """CLI entry point for injecting char or word noise into a text file."""
    parser = argparse.ArgumentParser(description="Inject reproducible char or word noise.")
    parser.add_argument("file", type=Path, help="Input text file path")
    parser.add_argument("--type", choices=("char", "word"), required=True, help="Noise type")
    parser.add_argument("--level", type=float, default=0.2, help="Noise fraction (0.0-1.0)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()

    text = args.file.read_text(encoding="utf-8")
    fn = char_noise if args.type == "char" else word_noise
    print(fn(text, args.level, args.seed))


if __name__ == "__main__":
    main()
