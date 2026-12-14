import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import guard as g


class Commands(unittest.TestCase):
    def test_refused(self):
        for c in ("git push origin main", "cd x && git push", "gh pr create --fill", "sudo rm -rf /tmp/x",
                  "curl -X POST https://example.com -d @data.json", "curl https://example.com --data a=1",
                  "terraform apply -auto-approve", "kubectl apply -f k.yaml", "gcloud run deploy api",
                  "bq query 'select 1'", "docker push image", "npm install -g tool", "npm publish",
                  "pip install pandas", "python3 -m pip install pandas", "scp f host:/tmp", "ssh host ls"):
            self.assertIsNotNone(g.refuse_command(c), c)

    def test_accepted(self):
        for c in ("python3 -m unittest discover -s tests", "git status", "git diff", "ls -la",
                  "python3 -m venv .venv && .venv/bin/pip install pandas", "curl https://example.com/doc",
                  "pytest -q", "python3 prototype/generate_data.py --rows 2000", "docker build -t proto ."):
            self.assertIsNone(g.refuse_command(c), c)


class Writes(unittest.TestCase):
    def test_roots_and_protected(self):
        with tempfile.TemporaryDirectory() as d:
            d = os.path.realpath(d)
            self.assertIsNone(g.refuse_write("runs/a/01-framing.md", d, ["."], [".claude", "CLAUDE.md", "tools"]))
            self.assertIsNotNone(g.refuse_write("tools/value.py", d, ["."], [".claude", "CLAUDE.md", "tools"]))
            self.assertIsNotNone(g.refuse_write("CLAUDE.md", d, ["."], ["CLAUDE.md"]))
            self.assertIsNotNone(g.refuse_write("../elsewhere.md", d, ["."], []))
            self.assertIsNotNone(g.refuse_write("/etc/hosts", d, ["."], []))
            self.assertIsNotNone(g.refuse_write("src/app.py", d, ["data-ai-harness-runs"], []))
            self.assertIsNone(g.refuse_write("data-ai-harness-runs/a/x.md", d, ["data-ai-harness-runs"], []))
            # a folder with a similar name is not the root
            self.assertIsNotNone(g.refuse_write("data-ai-harness-runs-bis/x.md", d, ["data-ai-harness-runs"], []))

    def test_symlink_leading_out(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as outside:
            d = os.path.realpath(d)
            os.symlink(outside, os.path.join(d, "leak"))
            self.assertIsNotNone(g.refuse_write("leak/x.md", d, ["."], []))


class Call(unittest.TestCase):
    def run_guard(self, call, args):
        payload = call if isinstance(call, str) else json.dumps(call)
        with mock.patch.object(sys, "stdin", io.StringIO(payload)), mock.patch.object(sys, "stderr", io.StringIO()):
            return g.main(args)

    def test_codes(self):
        with tempfile.TemporaryDirectory() as d:
            base = {"cwd": os.path.realpath(d)}
            args = ["--root", ".", "--protect", "tools"]
            self.assertEqual(self.run_guard(dict(base, tool_name="Bash", tool_input={"command": "ls"}), args), 0)
            self.assertEqual(self.run_guard(dict(base, tool_name="Bash", tool_input={"command": "git push"}), args), 2)
            self.assertEqual(self.run_guard(dict(base, tool_name="Write", tool_input={"file_path": "runs/a.md"}), args), 0)
            self.assertEqual(self.run_guard(dict(base, tool_name="Edit", tool_input={"file_path": "tools/a.py"}), args), 2)
            self.assertEqual(self.run_guard(dict(base, tool_name="Read", tool_input={"file_path": "/etc/hosts"}), args), 0)
            self.assertEqual(self.run_guard("not json", args), 2)


if __name__ == "__main__":
    unittest.main()
