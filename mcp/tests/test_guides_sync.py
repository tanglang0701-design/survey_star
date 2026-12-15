from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FILES = ("usage.md", "question-types.md", "exam.md", "webpage.md", "report.md")


def test_guides_match_skill_references():
    for name in FILES:
        src = REPO_ROOT / "skills" / "surveystar" / "references" / name
        dst = REPO_ROOT / "mcp" / "guides" / name
        assert src.exists(), f"missing skill reference: {src}"
        assert dst.exists(), f"missing mcp guide: {dst}"
        assert src.read_bytes() == dst.read_bytes(), f"{name} differs between skill references and mcp guides"
