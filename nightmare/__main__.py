import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from main import run_from_cli


def main():
    run_from_cli()


if __name__ == "__main__":
    main()
