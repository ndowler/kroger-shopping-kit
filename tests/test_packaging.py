"""Checks that the Claude Desktop extension manifest, skill and build stay valid."""
import asyncio
import json
import re
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

from fastmcp import Client

from kroger_mcp.server import create_server

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
SKILL = ROOT / "skill" / "kroger-shopping" / "SKILL.md"


def skill_body():
    return re.split(r"^---\s*$", SKILL.read_text(), maxsplit=2, flags=re.M)[2].strip()


class ManifestTests(unittest.TestCase):
    def test_required_fields(self):
        for key in ("manifest_version", "name", "version", "description", "author", "server"):
            self.assertIn(key, MANIFEST)
        self.assertIn("name", MANIFEST["author"])
        self.assertEqual(MANIFEST["server"]["type"], "uv")
        self.assertTrue((ROOT / MANIFEST["server"]["entry_point"]).is_file())

    def test_version_matches_pyproject(self):
        version = re.search(r'(?m)^version = "(.+)"$', (ROOT / "pyproject.toml").read_text())
        self.assertEqual(MANIFEST["version"], version.group(1))

    def test_env_references_defined_user_config(self):
        config = MANIFEST["user_config"]
        env = MANIFEST["server"]["mcp_config"]["env"]
        refs = {m for v in env.values() for m in re.findall(r"\$\{user_config\.(\w+)\}", v)}
        self.assertEqual(refs, set(config))
        self.assertTrue(config["client_secret"]["sensitive"])
        for field in config.values():
            self.assertIn(field["type"], {"string", "number", "boolean", "directory", "file"})

    def test_listed_tools_exist(self):
        async def names():
            async with Client(create_server()) as client:
                return {t.name for t in await client.list_tools()}
        real = asyncio.run(names())
        self.assertLessEqual({t["name"] for t in MANIFEST["tools"]}, real)

    def test_desktop_config_example_is_json(self):
        cfg = json.loads((ROOT / "claude_desktop_config.example.json").read_text())
        self.assertIn("kroger", cfg["mcpServers"])


class SkillTests(unittest.TestCase):
    def test_frontmatter(self):
        front = SKILL.read_text().split("---")[1]
        self.assertRegex(front, r"(?m)^name: kroger-shopping$")
        desc = re.search(r"(?m)^description: (.+)$", front).group(1)
        self.assertLessEqual(len(desc), 1024)

    def test_project_instructions_in_sync(self):
        text = (ROOT / "PROJECT-INSTRUCTIONS.md").read_text()
        self.assertIn(skill_body(), text)


class BuildTests(unittest.TestCase):
    def test_build_outputs(self):
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build.py")], check=True,
                       capture_output=True)
        with zipfile.ZipFile(ROOT / "dist" / "kroger-shopping.mcpb") as zf:
            names = set(zf.namelist())
        self.assertIn("manifest.json", names)
        self.assertIn("main.py", names)
        self.assertIn("src/kroger_mcp/server.py", names)
        self.assertFalse([n for n in names if ".env" in n or "token" in n or ".venv" in n])
        with zipfile.ZipFile(ROOT / "dist" / "kroger-shopping-skill.zip") as zf:
            self.assertIn("kroger-shopping/SKILL.md", zf.namelist())
