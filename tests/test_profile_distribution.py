from pathlib import Path

PROFILE = Path(__file__).resolve().parents[1] / "agents" / "shadow-price"


def test_distribution_includes_research_guidance():
    soul = (PROFILE / "SOUL.md").read_text(encoding="utf-8")
    for name in ("shadow-price-research", "metals-source-verification", "metals-snapshot-review"):
        assert name in soul
        skill = (PROFILE / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        assert f"name: {name}" in skill
        if name != "metals-source-verification":
            assert "age_at_snapshot_creation" in skill
    assert not (PROFILE / "config.yaml").exists()
    assert not (PROFILE / ".env").exists()
