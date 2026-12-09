"""Command line: python -m twi_voice_safety.cli validate data/prompts.csv"""

import sys

from . import prompts


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) != 2 or argv[0] != "validate":
        print("usage: python -m twi_voice_safety.cli validate PROMPTS.csv")
        return 2
    ps = prompts.load(argv[1])
    problems = prompts.validate(ps)
    for p in problems:
        print("problem:", p)
    cov = prompts.coverage(ps)
    print(f"{len(ps)} prompts. Filled in: " + ", ".join(f"{k} {v}" for k, v in cov.items()))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
