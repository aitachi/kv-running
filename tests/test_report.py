"""Check GitHub embeds using only the standard library."""
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReportTests(unittest.TestCase):
    def test_embeds(self):
        text = (ROOT / "README.md").read_text(encoding="utf8")
        body = text.split("<!-- BEGIN KV RESEARCH -->")[1].split("<!-- END KV RESEARCH -->")[0]
        self.assertEqual(body.count("```math"), 16)
        for formula in re.findall(r"`{3}math\n(.*?)\n`{3}", body, re.S):
            self.assertNotIn("<", formula)
        self.assertEqual(body.count("<details>"), body.count("</details>"))
        images = re.findall(r"!\[.*?\]\((docs/figures/[^)]+)\)", body)
        self.assertEqual(len(set(images)), 14)
        for path in images:
            self.assertTrue((ROOT / path).is_file(), path)
        self.assertTrue((ROOT / "docs/kv_research_report_zh.pdf").read_bytes().startswith(b"%PDF-"))

    def test_vectors(self):
        files = list((ROOT / "docs/figures").glob("*.svg"))
        self.assertEqual(len(files), 14)
        for path in files:
            root = ET.parse(path).getroot()
            self.assertIn("viewBox", root.attrib)
            self.assertIsNotNone(root.find("{*}title"))
            self.assertIsNotNone(root.find(".//{*}path"))
            self.assertIsNone(root.find(".//{*}image"))
