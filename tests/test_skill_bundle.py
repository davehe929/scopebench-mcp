import tempfile
import unittest
from pathlib import Path

from scopebench_mcp.skill_bundle import bundled_skill_root, export_skill


class SkillBundleTests(unittest.TestCase):
    def test_bundled_skill_has_valid_canonical_file(self) -> None:
        skill = bundled_skill_root().joinpath("SKILL.md")
        self.assertTrue(skill.is_file())
        text = skill.read_text(encoding="utf-8-sig")
        self.assertTrue(text.startswith("---\n"))
        self.assertIn("name: scopebench-mcp", text)

    def test_export_skill_copies_canonical_content(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "client-skills" / "scopebench-mcp"
            result = export_skill(destination)
            self.assertEqual(result, destination.resolve())
            self.assertEqual(
                (destination / "SKILL.md").read_bytes(),
                bundled_skill_root().joinpath("SKILL.md").read_bytes(),
            )

    def test_export_skill_refuses_to_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "scopebench-mcp"
            destination.mkdir()
            with self.assertRaises(FileExistsError):
                export_skill(destination)


if __name__ == "__main__":
    unittest.main()
