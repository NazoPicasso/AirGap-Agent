from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from airgap.tools.base import ToolSpec

ALLOWED_SUFFIXES = {".txt", ".md"}


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, max_length=200)


def make_file_search(root: Path, max_hits: int = 20) -> ToolSpec:
    root = Path(root).resolve()

    def fn(args: SearchArgs) -> str:
        q = args.query.lower()
        hits: list[str] = []
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in ALLOWED_SUFFIXES:
                continue
            real = p.resolve()
            if not real.is_relative_to(root):  # blocks symlink escapes
                continue
            for i, line in enumerate(real.read_text(errors="ignore").splitlines(), start=1):
                if q in line.lower():
                    hits.append(f"{real.relative_to(root)}:{i}: {line.strip()[:200]}")
                    if len(hits) >= max_hits:
                        return "\n".join(hits)
        return "\n".join(hits) if hits else "no matches"

    return ToolSpec(
        name="file_search",
        description='Search text/markdown files in the document store. args: {"query": "pump flow"}',
        args_model=SearchArgs,
        fn=fn,
    )
