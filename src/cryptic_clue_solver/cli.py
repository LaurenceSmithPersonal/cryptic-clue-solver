"""Solve one clue from the command line.

Run from the project folder, for example:
    uv run cryptic-clue-solver "Pain felt by some teachers (4)"
"""

import argparse
import asyncio
from collections.abc import Sequence

from cryptic_clue_solver.config import Settings, load_catalogue
from cryptic_clue_solver.llm import ModelUnavailableError
from cryptic_clue_solver.models import Clue
from cryptic_clue_solver.solver.graph import solve


def parse_arguments(arguments: Sequence[str] | None) -> argparse.Namespace:
    """Read the command line options."""
    parser = argparse.ArgumentParser(description="Solve a cryptic clue.")
    parser.add_argument(
        "clue", help='the clue and letter count, such as "Some clue (3,5)"'
    )
    parser.add_argument("--model", help="model id from models.toml")
    parser.add_argument(
        "--letters", help="known letters, with _ for each gap, such as A__E"
    )
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    """Solve a clue and print the result as JSON.

    Args:
        arguments: Command line arguments, or None to use the real ones.

    Raises:
        SystemExit: If the input is invalid or the model cannot be used.
    """
    options = parse_arguments(arguments)
    try:
        clue = Clue.parse(options.clue, options.letters)
        option = load_catalogue().get(options.model)
        result = asyncio.run(solve(clue, option, Settings()))
    except (ValueError, ModelUnavailableError) as error:
        raise SystemExit(str(error)) from error
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
