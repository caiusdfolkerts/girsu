import json
import unittest

from enrichment.acquire import museums


class Museums(unittest.TestCase):
    def test_collection_scope(self):
        source = {"P1": {"museum_no": "CBL CT 001"}, "P2": {"museum_no": "CBL CT 145"}}
        result = list(museums.chester_beatty(source))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["details"]["scope"], "collection")
        self.assertNotIn("resources", result[0])

    def test_ashmolean(self):
        xml = """<details class="object-overview">
        <dl><dt>Collection:</dt><dd>Ashmolean Museum</dd>
        <dt>Object number:</dt><dd>AN1974.365</dd>
        <dt>Text:</dt><dd>https://collections.ashmolean.org/object/745623</dd></dl>
        <p><a href="/objects/example">https://museumdata.uk/objects/example</a></p>
        <p><strong>Use licence for this record:</strong> CC BY-NC</p></details>""".encode()
        row = museums.parse_ashmolean(xml, "AN1974.365", "P248918")
        self.assertEqual(row["identifiers"][0]["value"], "745623")
        self.assertEqual(row["details"]["rights"], "CC BY-NC")
        self.assertIsNone(museums.parse_ashmolean(xml, "AN1974.364", "P248917"))

    def test_commons_requires_inventory_in_description(self):
        body = """<html><body><table class="fileinfotpl"><tr><td>Caption: AO 246</td></tr>
        <tr><td id="fileinfotpl_aut">Author</td><td>Example</td></tr></table>
        <span class="licensetpl_short">Public domain</span>
        <div id="file"><a href="https://upload.wikimedia.org/file.jpg">File</a></div>
        </body></html>""".encode()
        match = museums.parse_commons(body, "https://example.test/ao246")
        self.assertEqual(match[0], 246)
        self.assertEqual(match[1]["credit"], "Example")
        self.assertIsNone(museums.parse_commons(body.replace(b"AO 246", b""), "https://example.test/ao246"))

    def test_pushkin_tabs_with_a_shared_drawing(self):
        body = """<html><body>
        <h1>№ I2б 1174</h1><p><b>Номер CDLI:</b> P500267</p>
        <li data-id="face_autograph"><img src="same.jpg"></li>
        <li data-id="rear_autograph"><img src="same.jpg"></li>
        <li data-id="left_res1"><img src="other.jpg"></li></body></html>""".encode()
        row = museums.parse_pushkin(body, museums.PUSHKIN, {"P500267": {"museum_no": "GMII 1174"}})
        self.assertEqual(row["status"], "confirmed")
        self.assertEqual(row["issues"][0]["kind"], "shared_face_file")
        front, back, other = row["resources"]
        self.assertEqual([front["face"], back["face"]], ["obverse", "reverse"])
        self.assertTrue(all(r["status"] == r["face_status"] == "candidate" for r in (front,back)))
        self.assertNotIn("status", other)
        self.assertEqual(len(museums.check_pushkin_faces(row)["issues"]), 1)

    def test_pushkin(self):
        body = """<html><body>
        <h1>№ I2б 215</h1><p><b>Номер CDLI:</b> P499281</p>
        <p><b>Номер BDTNS:</b> 001530</p><p><b>Размеры:</b> 5,0 × 4,4 см</p>
        <li data-id="face_res1"><img src="face/photo.jpg"></li>
        <li data-id="rear_autograph"><img src="rear/copy.jpg"></li></body></html>""".encode()
        url = museums.PUSHKIN + "data/cuneiforms/i2b_215/index.php"
        row = museums.parse_pushkin(body, url, {"P499281": {"museum_no": "GMII 0215"}})
        self.assertEqual(row["status"], "confirmed")
        self.assertEqual(row["identifiers"][1]["value"], "001530")
        self.assertEqual(row["resources"][1]["face"], "reverse")
        self.assertEqual(row["resources"][0]["url"], url.replace("index.php", "face/photo.jpg"))
        row = museums.parse_pushkin(body, url, {"P499281": {"museum_no": "GMII 0216"}})
        self.assertEqual(row["status"], "asserted")
        self.assertTrue(row["issues"])
        self.assertIsNone(museums.parse_pushkin(body, url, {}))

    def test_leiden(self):
        row = {"museum_no": "BM 024089 + LB 0029", "artifact_type": {"artifact_type": "tablet"},
               "collections": [{"collection": {"collection": "de Liagre Böhl Collection"}}],
               "materials": [{"material": {"material": "clay"}}]}
        result = next(museums.leiden({"P134231": row}))
        self.assertEqual(result["details"]["applies_to"], "LB 0029")
        self.assertEqual(result["details"]["scope"], "collection")
        row["artifact_type"]["artifact_type"] = "tag"
        self.assertEqual(list(museums.leiden({"P134231": row})), [])

    def test_istanbul(self):
        records = {"P1": {"museum_no": "Ist L 00017"}, "P2": {"museum_no": "Ist L — ?"},
                   "P3": {"museum_no": "Ist L 00001 + Ist L 00002"}}
        result = list(museums.istanbul(records))
        self.assertEqual([x["source_id"] for x in result], ["P1"])
        self.assertEqual(result[0]["details"]["scope"], "collection")

    def test_carmentis(self):
        fields = {"Inventory number": ["O.00103"], "Owner": ["Bruxelles"], "Place": ["Umma"]}
        manifest = {"id": "https://example.test/manifest",
                    "metadata": [{"label": {"en": [k]}, "value": {"en": v}} for k, v in fields.items()],
                    "items": []}
        body = json.dumps(manifest).encode()
        row = museums.parse_carmentis(body, "https://example.test/1", "P135221", 103)
        self.assertEqual(row["object"]["museum_no"], "O.00103")
        self.assertEqual(row["issues"][0]["kind"], "provenience_review")
        self.assertNotIn("resources", row)
        with self.assertRaises(ValueError):
            museums.parse_carmentis(body, "https://example.test/1", "P135221", 104)
