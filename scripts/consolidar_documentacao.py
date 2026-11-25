"""Rebuild or check both distributed manuals from the canonical project documents."""
import argparse
import posixpath
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ("DOCUMENTACAO_UNIFICADA.md", "ARTIFEX_DOCUMENTACAO_UNIFICADA.md")


def render():
    sources = [ROOT / "README.md", ROOT / "AGENTS.md", *sorted((ROOT / "docs").glob("*.md")),
               ROOT / "contracts/README.md", *sorted((ROOT / "prompts").glob("*.md"))]
    sections = ["# PEMARA ARTIFEX — Manual de produto e engenharia",
                "Edição consolidada a partir dos capítulos canônicos. O plano de implantação está no capítulo 13 e o roteiro de aceite no capítulo 12."]
    for source in sources:
        relative = source.relative_to(ROOT).as_posix()
        def local_link(match):
            label, target = match.groups()
            if target.startswith(("#", "/", "http:", "https:", "mailto:")):
                return match.group()
            return f"[{label}]({posixpath.normpath(posixpath.join(posixpath.dirname(relative), target))})"
        body = re.sub(r"\[([^\]\n]+)\]\(([^\s()]+)\)", local_link, source.read_text("utf-8").strip())
        sections.append(f"## Fonte [{relative}]({relative})\n\n{body}")
    return "\n\n---\n\n".join(sections) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manual = render()
    for name in TARGETS:
        path = ROOT / name
        if args.check:
            if not path.exists() or path.read_text("utf-8") != manual:
                raise SystemExit(f"Manual desatualizado: {name}")
        else:
            path.write_text(manual, encoding="utf-8")
    print("Manuais conferidos." if args.check else "Manuais atualizados.")

