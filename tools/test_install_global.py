import tempfile
import unittest
from pathlib import Path

import install_global as i


class Test(unittest.TestCase):
    def setUp(self):
        self.target = Path(tempfile.mkdtemp())
        self.profiles = self.target / "profiles-test"

    def test_installs_and_adapts_paths(self):
        i.install(self.target, self.profiles)
        for rel, text in i.generate(self.target, self.profiles).items():
            self.assertTrue((self.target / rel).is_file(), rel)
            if rel.startswith("agents/") or rel.endswith("SKILL.md"):
                for relative in ("`methods/", "`profiles/", " tools/value.py", "`tools/", "`runs/", " runs/<",
                                 "`CLAUDE.md`.", "`framer`", "`developer`", "$CLAUDE_PROJECT_DIR/tools"):
                    self.assertNotIn(relative, text, rel)
                self.assertIn("# Common rules of the harness", text, rel)
        skill = (self.target / i.SKILL / "SKILL.md").read_text()
        self.assertIn("name: data-ai-harness", skill)
        self.assertIn("`data-ai-designer`", skill)
        self.assertIn("`data-ai-market-analyst`", skill)
        self.assertIn("`data-ai-ux-designer`", skill)
        self.assertTrue((self.target / i.SKILL / "methods/product-mode.md").is_file())
        self.assertIn("data-ai-harness-runs/<", skill)
        agent = (self.target / "agents/data-ai-challenger.md").read_text()
        self.assertIn("name: data-ai-challenger", agent)
        self.assertIn("Reserved for the /data-ai-harness command.", agent)
        self.assertIn('--root "$CLAUDE_PROJECT_DIR/data-ai-harness-runs"', agent)

    def test_reinstalls_then_uninstalls(self):
        i.install(self.target, self.profiles)
        i.install(self.target, self.profiles)
        i.uninstall(self.target)
        self.assertFalse((self.target / i.SKILL).exists())
        self.assertEqual(list((self.target / "agents").iterdir()), [])

    def test_refuses_to_overwrite(self):
        p = self.target / "agents/data-ai-framer.md"
        p.parent.mkdir()
        p.write_text("mine")
        with self.assertRaises(i.InstallError):
            i.install(self.target, self.profiles)
        self.assertEqual(p.read_text(), "mine")
        self.assertFalse((self.target / i.SKILL).exists())

    def test_refuses_to_remove_an_edited_file(self):
        i.install(self.target, self.profiles)
        (self.target / "agents/data-ai-framer.md").write_text("edited")
        with self.assertRaises(i.InstallError):
            i.uninstall(self.target)
        self.assertTrue((self.target / i.SKILL / "SKILL.md").exists())


if __name__ == "__main__":
    unittest.main()
