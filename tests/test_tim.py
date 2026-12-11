"""Checks for the TIM tool: python3 -m unittest discover -s tests"""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import tim  # noqa: E402


def run(root, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            code = tim.main(["--root", str(root)] + list(args))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            if not isinstance(e.code, int) and e.code:
                print(e.code)
    return code, out.getvalue()


def set_body(path, text, **meta):
    m, _ = tim.read_doc(path)
    m.update(meta)
    tim.write_doc(path, m, text)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "memory-repo"
        self.root.mkdir()
        os.environ["TIM_NOW"] = "2026-06-01T09:00:00+02:00"
        run(self.root, "init")

    def tearDown(self):
        os.environ.pop("TIM_NOW", None)
        self.tmp.cleanup()

    def ingest(self, text, title="Product team", type_="team", body=None, conf="internal"):
        _, out = run(self.root, "capture", "--text", text, "--by", "test")
        iid = out.split()[0]
        run(self.root, "begin", iid)
        _, out = run(self.root, "new", type_, title, "--confidentiality", conf)
        nid, rel = out.split("\n")[0].split()
        set_body(self.root / rel, body or f"# {title}\n\nA test team.\n\n## Scope\n\n- Everything.\n", provenance=[iid], status="active")
        code, out = run(self.root, "finish", iid, "--notes", nid, "--summary", "test")
        self.assertEqual(code, 0, out)
        return iid, nid, self.root / rel


class TestCycle(Base):
    def test_empty_repo_is_valid(self):
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_ingest_then_check(self):
        self.ingest("The product team owns the roadmap.")
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)
        self.assertIn("Product team", (self.root / "index/catalog.jsonl").read_text())

    def test_capture_is_idempotent_and_begin_detects_done(self):
        iid, _, _ = self.ingest("A fact.")
        _, out = run(self.root, "capture", "--text", "A fact.")
        self.assertIn("already captured", out)
        _, out = run(self.root, "begin", iid)
        self.assertIn("ALREADY PROCESSED", out)

    def test_secrets_are_refused(self):
        code, out = run(self.root, "capture", "--text", "The server password: hunter22")
        self.assertNotEqual(code, 0)
        self.assertIn("secret", out)
        self.assertEqual(list((self.root / "inbox").rglob("in-*.md")), [])

    def test_secret_in_note_blocks_check(self):
        _, _, path = self.ingest("x")
        set_body(path, "# Product team\n\nA team.\n\n## Scope\n\n- key sk-ABCDEFGHIJKLMNOPQRSTUVWX\n")
        run(self.root, "index")
        code, out = run(self.root, "check")
        self.assertNotEqual(code, 0)
        self.assertIn("secret", out)

    def test_structure_is_normalized(self):
        _, _, path = self.ingest("x", body="# Product team\n\n- A bullet first.\n\n## Responsibilities\n\n- alias of Scope\n\n## Misc\n\n- unknown\n")
        text = path.read_text()
        self.assertIn("A bullet first.\n\n## Scope", text)
        self.assertIn("### Misc", text)
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_section_order_is_an_error_before_normalize(self):
        _, _, path = self.ingest("x")
        set_body(path, "# Product team\n\nA team.\n\n## Members\n\n- a\n\n## Scope\n\n- b\n")
        run(self.root, "index")
        code, out = run(self.root, "check")
        self.assertNotEqual(code, 0)
        self.assertIn("out of order", out)
        run(self.root, "normalize")
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_links_must_be_declared(self):
        _, nid, _ = self.ingest("x")
        _, _, path2 = self.ingest("y", title="Sales team")
        set_body(path2, "# Sales team\n\nA team.\n\n## Interfaces\n\n- With the [Product team](product-team.md).\n")
        run(self.root, "index")
        code, out = run(self.root, "check")
        self.assertIn("missing from the links field", out)
        set_body(path2, path2.read_text().split("\n---\n", 1)[1], links=[nid])
        run(self.root, "index")
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_filter_mode_keeps_nothing(self):
        doc = self.root.parent / "contract.txt"
        doc.write_text("Confidential contract.")
        _, out = run(self.root, "capture", "--filter", "--attach", str(doc))
        iid = out.split()[0]
        self.assertFalse(doc.exists())
        self.assertTrue((self.root / ".filtering" / iid).is_dir())
        run(self.root, "begin", iid)
        run(self.root, "finish", iid, "--summary", "nothing kept")
        self.assertFalse((self.root / ".filtering" / iid).exists())
        self.assertNotIn("Confidential contract", "".join(p.read_text() for p in (self.root / "inbox").rglob("*.md")))

    def test_bundle_respects_confidentiality(self):
        self.ingest("a", title="Public team", conf="public")
        self.ingest("b", title="Secret team", conf="restricted")
        _, out = run(self.root, "bundle", "--max", "public")
        self.assertIn("Public team", out)
        self.assertNotIn("Secret team", out)
        _, out = run(self.root, "bundle", "--max", "restricted")
        self.assertIn("Secret team", out)

    def test_brief_refuses_above_level(self):
        self.ingest("b", title="Secret team", conf="restricted")
        code, _ = run(self.root, "brief", "Secret team", "--max", "internal")
        self.assertNotEqual(code, 0)

    def test_questions_cycle(self):
        _, nid, _ = self.ingest("x")
        for t in ["Who leads the product team this year?", "Which tool holds the product roadmap?",
                  "How many people are on the product team?"]:
            code, out = run(self.root, "question", "add", "--theme", "teams", "--level", "simple", "--text", t,
                            "--reason", "test", "--notes", nid, "--to", "Product team")
            self.assertEqual(code, 0, out)
        code, _ = run(self.root, "question", "add", "--theme", "teams", "--text", "Too short?", "--reason", "t")
        self.assertNotEqual(code, 0)
        _, out = run(self.root, "question", "next")
        qid = out.split()[0]
        _, out = run(self.root, "capture", "--text", "Alex, since January.", "--answers", qid)
        iid = out.split()[0]
        run(self.root, "begin", iid)
        run(self.root, "finish", iid, "--summary", "answer")
        q = [q for q in tim.load_questions(self.root) if q["id"] == qid][0]
        self.assertEqual(q["state"], "answered")
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_mv_rewrites_links(self):
        _, nid, _ = self.ingest("x")
        _, _, path2 = self.ingest("y", title="Sales team")
        set_body(path2, "# Sales team\n\nA team.\n\n## Interfaces\n\n- With the [Product team](product-team.md).\n", links=[nid])
        run(self.root, "mv", "memory/teams/product-team.md", "memory/teams/product.md")
        self.assertIn("(product.md)", path2.read_text())
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_save_pushes_and_confirms(self):
        remote = Path(self.tmp.name) / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
        for a in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"],
                  ["remote", "add", "origin", str(remote)]):
            subprocess.run(["git", "-C", str(self.root)] + a, check=True)
        self.ingest("x")
        code, out = run(self.root, "save", "-m", "test")
        self.assertEqual(code, 0, out)
        self.assertIn("SAVED to the remote", out)


class TestRepository(unittest.TestCase):
    def test_demo_is_valid(self):
        code, out = run(REPO / "examples" / "demo", "check")
        self.assertEqual(code, 0, out)

    def test_repository_is_valid(self):
        code, out = run(REPO, "check")
        self.assertEqual(code, 0, out)

    def test_every_type_has_a_structure(self):
        self.assertEqual(set(tim.TYPES), set(tim.NS["types"]))
        for t, sp in tim.NS["types"].items():
            if not sp.get("free"):
                self.assertTrue(any(s.get("default") for s in sp["sections"]), t)


if __name__ == "__main__":
    unittest.main()
