"""Contrôles de l'outil TIM : python3 -m unittest discover -s tests"""
import contextlib
import io
import json
import os
import re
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
        self.root = Path(self.tmp.name)
        os.environ["TIM_NOW"] = "2026-06-01T09:00:00+02:00"
        run(self.root, "init")

    def tearDown(self):
        os.environ.pop("TIM_NOW", None)
        self.tmp.cleanup()

    def ingest(self, text, title="Pôle produit", type_="team", body=None, conf="interne"):
        _, out = run(self.root, "capture", "--text", text, "--by", "test")
        iid = out.split()[0]
        run(self.root, "begin", iid)
        _, out = run(self.root, "new", type_, title, "--confidentiality", conf)
        nid, rel = out.split("\n")[0].split()
        set_body(self.root / rel, body or f"# {title}\n\nUne équipe de test.\n\n## Périmètre\n\n- Tout.\n", provenance=[iid], status="active")
        code, out = run(self.root, "finish", iid, "--notes", nid, "--summary", "test")
        self.assertEqual(code, 0, out)
        return iid, nid, self.root / rel


class TestCycle(Base):
    def test_empty_repo_is_valid(self):
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_ingest_then_check(self):
        self.ingest("L'équipe produit décide de la feuille de route.")
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)
        self.assertIn("Pôle produit", (self.root / "index/catalog.jsonl").read_text())

    def test_capture_is_idempotent_and_begin_detects_done(self):
        iid, _, _ = self.ingest("Un fait.")
        _, out = run(self.root, "capture", "--text", "Un fait.")
        self.assertIn("déjà capturé", out)
        _, out = run(self.root, "begin", iid)
        self.assertIn("DÉJÀ TRAITÉ", out)

    def test_secrets_are_refused(self):
        code, out = run(self.root, "capture", "--text", "Le mot de passe: hunter22 du serveur")
        self.assertNotEqual(code, 0)
        self.assertIn("secret", out)
        self.assertEqual(list((self.root / "inbox").rglob("in-*.md")), [])

    def test_secret_in_note_blocks_check(self):
        _, _, path = self.ingest("x")
        set_body(path, "# Pôle produit\n\nUne équipe.\n\n## Périmètre\n\n- clé sk-ABCDEFGHIJKLMNOPQRSTUVWX\n")
        run(self.root, "index")
        code, out = run(self.root, "check")
        self.assertNotEqual(code, 0)
        self.assertIn("secret", out)

    def test_structure_is_normalised(self):
        _, _, path = self.ingest("x", body="# Pôle produit\n\n- Une puce d'abord.\n\n## Responsabilités\n\n- alias de Périmètre\n\n## Divers\n\n- inconnu\n")
        text = path.read_text()
        self.assertIn("Une puce d'abord.\n\n## Périmètre", text)
        self.assertIn("### Divers", text)
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_unknown_section_order_is_an_error_before_normalise(self):
        _, _, path = self.ingest("x")
        set_body(path, "# Pôle produit\n\nUne équipe.\n\n## Membres\n\n- a\n\n## Périmètre\n\n- b\n")
        run(self.root, "index")
        code, out = run(self.root, "check")
        self.assertNotEqual(code, 0)
        self.assertIn("hors d'ordre", out)
        run(self.root, "normalise")
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_links_must_be_declared(self):
        _, nid, path = self.ingest("x")
        _, _, path2 = self.ingest("y", title="Pôle vente")
        set_body(path2, "# Pôle vente\n\nUne équipe.\n\n## Interfaces\n\n- Avec le [Pôle produit](pole-produit.md).\n")
        run(self.root, "index")
        code, out = run(self.root, "check")
        self.assertIn("absent du champ links", out)
        m, b = tim.read_doc(path2)
        m["links"] = [nid]
        tim.write_doc(path2, m, b)
        run(self.root, "index")
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_filtrage_keeps_nothing(self):
        doc = self.root / "contrat.txt"
        doc.write_text("Contrat confidentiel.")
        _, out = run(self.root, "capture", "--filtrage", "--attach", str(doc))
        iid = out.split()[0]
        self.assertFalse(doc.exists())
        self.assertTrue((self.root / ".filtrage" / iid).is_dir())
        run(self.root, "begin", iid)
        run(self.root, "finish", iid, "--summary", "rien gardé")
        self.assertFalse((self.root / ".filtrage" / iid).exists())
        self.assertNotIn("Contrat confidentiel", "".join(p.read_text() for p in (self.root / "inbox").rglob("*.md")))

    def test_bundle_respects_confidentiality(self):
        self.ingest("a", title="Équipe publique", conf="public")
        self.ingest("b", title="Équipe secrète", conf="restreint")
        _, out = run(self.root, "bundle", "--max", "public")
        self.assertIn("Équipe publique", out)
        self.assertNotIn("Équipe secrète", out)
        _, out = run(self.root, "bundle", "--max", "restreint")
        self.assertIn("Équipe secrète", out)

    def test_brief_refuses_above_level(self):
        self.ingest("b", title="Équipe secrète", conf="restreint")
        code, out = run(self.root, "brief", "Équipe secrète", "--max", "interne")
        self.assertNotEqual(code, 0)

    def test_questions_cycle(self):
        _, nid, _ = self.ingest("x")
        for i, t in enumerate(["Qui anime le pôle produit cette année ?", "Quel outil sert à la feuille de route ?",
                               "Combien de personnes compte le pôle produit ?"]):
            code, out = run(self.root, "question", "add", "--theme", "équipes", "--niveau", "simple", "--text", t,
                            "--reason", "test", "--notes", nid, "--to", "Pôle produit")
            self.assertEqual(code, 0, out)
        code, out = run(self.root, "question", "add", "--theme", "équipes", "--text", "Trop court ?", "--reason", "t")
        self.assertNotEqual(code, 0)
        code, out = run(self.root, "question", "next")
        qid = out.split()[0]
        _, out = run(self.root, "capture", "--text", "Camille, depuis janvier.", "--answers", qid)
        iid = out.split()[0]
        run(self.root, "begin", iid)
        run(self.root, "finish", iid, "--summary", "réponse")
        q = [q for q in tim.load_questions(self.root) if q["id"] == qid][0]
        self.assertEqual(q["state"], "répondue")
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_mv_rewrites_links(self):
        _, nid, path = self.ingest("x")
        _, _, path2 = self.ingest("y", title="Pôle vente")
        set_body(path2, "# Pôle vente\n\nUne équipe.\n\n## Interfaces\n\n- Avec le [Pôle produit](pole-produit.md).\n", links=[nid])
        run(self.root, "mv", "memory/teams/pole-produit.md", "memory/teams/produit.md")
        self.assertIn("(produit.md)", path2.read_text())
        code, out = run(self.root, "check")
        self.assertEqual(code, 0, out)

    def test_save_pushes_and_confirms(self):
        remote = self.root.parent / (self.root.name + "-remote.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
        for a in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"],
                  ["remote", "add", "origin", str(remote)]):
            subprocess.run(["git", "-C", str(self.root)] + a, check=True)
        self.ingest("x")
        code, out = run(self.root, "save", "-m", "test")
        self.assertEqual(code, 0, out)
        self.assertIn("ENREGISTRÉ sur le dépôt distant", out)


class TestRepository(unittest.TestCase):
    def test_demo_is_valid(self):
        code, out = run(REPO / "examples" / "demo", "check")
        self.assertEqual(code, 0, out)

    def test_repository_is_valid(self):
        code, out = run(REPO, "check")
        self.assertEqual(code, 0, out)

    def test_every_type_has_a_structure(self):
        self.assertEqual(set(tim.TYPES), set(tim.FS["types"]))
        for t, sp in tim.FS["types"].items():
            if not sp.get("libre"):
                self.assertTrue(any(s.get("defaut") for s in sp["sections"]), t)


if __name__ == "__main__":
    unittest.main()
