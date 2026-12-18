"""Checks on the files Dify reads when it packages and installs the plugin."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

# Tags the Dify plugin daemon accepts in a manifest (pkg/entities/manifest_entities/tags.go).
ALLOWED_TAGS = {
    "search", "image", "videos", "weather", "finance", "design", "travel", "social", "news", "medical",
    "productivity", "education", "business", "entertainment", "utilities", "agent", "rag", "trigger", "other",
}


def load(path):
    return yaml.safe_load((ROOT / path).read_text())


def test_manifest_and_provider_tags_are_ones_dify_accepts():
    assert set(load("manifest.yaml")["tags"]) <= ALLOWED_TAGS
    assert set(load("provider/traceroot.yaml")["identity"]["tags"]) <= ALLOWED_TAGS


def test_every_listed_file_exists():
    manifest = load("manifest.yaml")
    assert (ROOT / "_assets" / manifest["icon"]).is_file()
    assert (ROOT / manifest["privacy"]).is_file()
    for provider_path in manifest["plugins"]["tools"]:
        provider = load(provider_path)
        assert (ROOT / provider["extra"]["python"]["source"]).is_file()
        for tool_path in provider["tools"]:
            assert (ROOT / load(tool_path)["extra"]["python"]["source"]).is_file()


def test_author_matches_everywhere():
    manifest = load("manifest.yaml")
    provider = load("provider/traceroot.yaml")
    assert provider["identity"]["author"] == manifest["author"]
    for tool_path in provider["tools"]:
        assert load(tool_path)["identity"]["author"] == manifest["author"]
