"""Export the canonical scopebench-mcp Agent Skill bundled in the wheel."""

from __future__ import annotations

import argparse
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path


def bundled_skill_root() -> Traversable:
    """Return the installed Skill directory, with a source-tree fallback."""

    installed = files("scopebench_mcp").joinpath("_bundled_skill", "scopebench-mcp")
    if installed.is_dir():
        return installed

    source_tree = Path(__file__).resolve().parents[2] / "skill" / "scopebench-mcp"
    if source_tree.is_dir():
        return source_tree

    raise FileNotFoundError("the canonical scopebench-mcp Skill is not bundled")


def export_skill(destination: str | Path) -> Path:
    """Copy the bundled Skill to a new, caller-selected directory."""

    target = Path(destination).expanduser().resolve()
    if target.exists():
        raise FileExistsError(
            f"destination already exists: {target}; choose a new directory "
            "or remove the old Skill explicitly"
        )

    target.mkdir(parents=True)
    _copy_tree(bundled_skill_root(), target)
    return target


def _copy_tree(source: Traversable, destination: Path) -> None:
    for child in source.iterdir():
        output = destination / child.name
        if child.is_dir():
            output.mkdir()
            _copy_tree(child, output)
        else:
            output.write_bytes(child.read_bytes())


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Export the canonical scopebench-mcp Agent Skill from this package."
    )
    parser.add_argument(
        "destination",
        help="new destination directory, including the final scopebench-mcp folder name",
    )
    args = parser.parse_args(argv)

    try:
        target = export_skill(args.destination)
    except (FileExistsError, FileNotFoundError) as exc:
        parser.error(str(exc))
    print(target)


if __name__ == "__main__":
    main()
