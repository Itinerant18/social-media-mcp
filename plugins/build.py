"""Materialize the shared slash-command skills into each host's plugin layout."""
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED = ROOT / "shared" / "skills"
HOSTS = ["claude-code", "codex", "antigravity"]


def main():
    for host in HOSTS:
        for skill in SHARED.iterdir():
            destination = ROOT / host / "skills" / skill.name
            destination.mkdir(parents=True, exist_ok=True)
            shutil.copy2(skill / "SKILL.md", destination / "SKILL.md")

    commands = ROOT / "opencode" / "commands"
    commands.mkdir(parents=True, exist_ok=True)
    for skill in SHARED.iterdir():
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        # OpenCode commands accept `description` but have no `name` field.
        text = re.sub(r"^name:.*\n", "", text, count=1, flags=re.MULTILINE)
        (commands / f"{skill.name}.md").write_text(text, encoding="utf-8")
    print("Plugin files generated.")


if __name__ == "__main__":
    main()
