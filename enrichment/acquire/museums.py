"""Non-US museum catalogues. Cache the original public HTML for repeatable extraction."""
import argparse
import gzip
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests
from lxml import etree, html

PUSHKIN = "https://cuneiform.pushkinmuseum.art/"
PUSHKIN_LIST = urljoin(PUSHKIN, "reference/mesto_proishozhdeniya/girsu/index.php")
USER_AGENT = "GirsuCatalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)"
CARMENTIS = "https://carmentis.kmkg-mrah.be/"
COMMONS = "https://commons.wikimedia.org/wiki/"
MDS = "https://museumdata.uk/object-search/?q="


class Cache:
    def __init__(self, path):
        self.path = Path(path)
        self.path.mkdir(exist_ok=True, parents=True)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self.rules = {}
        self.last = {}

    def fetch(self, url):
        key = hashlib.sha256(url.encode()).hexdigest()
        file = self.path / (key + ".gz")
        if file.exists():
            return gzip.decompress(file.read_bytes())
        origin = "https://" + urlsplit(url).netloc
        if not url.startswith(origin + "/"):
            raise ValueError(url)
        if origin not in self.rules:
            robots = self.session.get(origin + "/robots.txt", timeout=30)
            rules = RobotFileParser()
            if robots.status_code not in (404, 410):
                robots.raise_for_status()
                if not robots.text.lstrip().startswith("<"):
                    rules.parse(robots.text.splitlines())
                else:
                    rules.parse([])
            else:
                rules.parse([])
            self.rules[origin] = rules
            self.last[origin] = time.monotonic()
        rules = self.rules[origin]
        if not rules.can_fetch(USER_AGENT, url):
            raise PermissionError(url)
        delay = max(3, rules.crawl_delay(USER_AGENT) or 0)
        time.sleep(max(0, delay - (time.monotonic() - self.last[origin])))
        response = self.session.get(url, timeout=40, allow_redirects=False)
        self.last[origin] = time.monotonic()
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError((response.status_code, url))
        file.write_bytes(gzip.compress(response.content, mtime=0))
        return response.content


def corpus(path):
    with gzip.open(path) as source:
        for line in source:
            record = json.loads(line)
            yield f"P{record['id']:06d}", record


def check_pushkin_faces(row):
    """Keep both tab labels when one file is listed under different faces."""
    labels = {}
    for item in row.get("resources", ()):
        if face := item.get("face"):
            labels.setdefault(item["url"], set()).add(face)
    for url, faces in labels.items():
        if len(faces) < 2:
            continue
        issue = dict(kind="shared_face_file", url=url, labels=sorted(faces),
                     detail="The Pushkin catalogue uses one file under different surface labels. "
                            "The surfaces shown remain unverified.")
        if issue not in row.setdefault("issues", []):
            row["issues"].append(issue)
        for item in row["resources"]:
            if item["url"] == url and item.get("face"):
                item.update(status="candidate", face_status="candidate")
    return row


def parse_pushkin(body, url, records):
    page = html.fromstring(body.decode())
    inventory = page.xpath("normalize-space(//h1)")
    fields = {b.text_content().strip(": "): b.tail.strip() for b in
              page.xpath("//p/b") if b.tail}
    pid = fields.get("Номер CDLI")
    if pid not in records:
        return None
    record = records[pid]
    match = re.fullmatch(r"№\s*I\s*2\s*б\s*(\d+)", inventory)
    catalog_no = re.fullmatch(r"GMII (?:1\.2\.b\.)?(\d+)", record.get("museum_no") or "")
    confirmed = match and catalog_no and int(match[1]) == int(catalog_no[1])
    faces = {"face": "obverse", "rear": "reverse", "left": "left", "right": "right",
             "top": "top", "bottom": "bottom"}
    resources = []
    for side, face in faces.items():
        images = page.xpath(f'//li[@data-id="{side}_res1"]//img/@src')
        for image in images:
            photo = {"kind": "photo", "face": face, "url": urljoin(url, image)}
            alternate = []
            for view in page.xpath(f'//li[starts-with(@data-id,"{side}_")]'):
                angle = re.fullmatch(rf"{side}_(\d+)", view.get("data-id"))
                if angle:
                    for src in view.xpath(".//img/@src"):
                        alternate.append({"light": angle[1], "url": urljoin(url, src)})
            if alternate:
                photo["alternate_lighting"] = alternate
            resources.append(photo)
        drawings = page.xpath(f'//li[@data-id="{side}_autograph"]//img/@src')
        for drawing in drawings:
            resources.append({"kind": "hand_copy", "face": face, "url": urljoin(url, drawing)})
    for viewer in page.xpath('//li[@data-id="view-360"]//a/@href'):
        resources.append({"kind": "viewer_360", "url": urljoin(url, viewer)})
    for resource in resources:
        resource["rights"] = "© ГМИИ им. А.С. Пушкина, 2021 (site footer)"
        resource["credit"] = "Pushkin State Museum of Fine Arts"
    for label, kind in [("Транслитерация", "transliteration"), ("Перевод", "translation")]:
        tabs = page.xpath(f'//button[normalize-space(.)="{label}"]/@aria-controls')
        if tabs and page.xpath(f'normalize-space(//*[@data-id="{tabs[0]}"])'):
            resources.append({"kind": kind, "url": url, "label": label,
                              "credit": "Pushkin State Museum of Fine Arts",
                              "rights": "© ГМИИ им. А.С. Пушкина, 2021 (site footer)"})
    obj = {"museum_no": inventory.removeprefix("№ ").strip(),
           "collection": "Pushkin State Museum of Fine Arts, Moscow"}
    for field, key in [("Материал", "material"), ("Размеры", "dimensions"),
                       ("Источник поступления", "acquisition")]:
        if fields.get(field):
            obj[key] = fields[field]
    ids = [{"scheme": "pushkin", "value": url.split("/")[-2], "url": url}]
    if fields.get("Номер BDTNS"):
        ids.append({"scheme": "bdtns", "value": fields["Номер BDTNS"]})
    row = {"source_id": pid, "source": "pushkin", "url": url,
           "status": "confirmed" if confirmed else "asserted",
           "basis": "Museum CDLI field and inventory number" if confirmed else "Museum CDLI field",
           "object": obj, "identifiers": ids, "resources": resources,
           "details": {"sha256": hashlib.sha256(body).hexdigest(),
                       "catalogue": PUSHKIN_LIST}}
    if not confirmed:
        row["issues"] = [{"kind": "inventory_check", "detail": record.get("museum_no") or "missing"}]
    citation = page.xpath('normalize-space(//*[@data-id="text"])').partition("Библиография:")[2]
    number = re.search(r"2014\..*?\[(\d+)\]", citation)
    if number:
        row["publications"] = [{
            "key": "pushkin:ctpsm1", "type": "museum_reference",
            "designation": "CTPSM 1", "reference": number[1], "year": "2014",
            "authors": "Б. И. Перлов, Ю. А. Савельев",
            "title": "Клинописные тексты в собрании ГМИИ им. А.С. Пушкина. Т. 1: Административные тексты из Телло периода III династии Ура",
        }]
    elif citation.lstrip().startswith("Perlov B. The Families"):
        row["publications"] = [{
            "key": "pushkin:perlov1980", "type": "museum_reference", "year": "1980",
            "authors": "B. Perlov", "reference": "77–81", "designation": "Mesopotamia 8",
            "title": "The Families of the Ensi’s Ur-Bau and Gudea and their Funerary Cult",
        }]
    return check_pushkin_faces(row)


def pushkin(cache, records):
    inventories = set()
    for record in records.values():
        number = re.fullmatch(r"GMII (?:1\.2\.b\.)?(\d+)", record.get("museum_no") or "")
        if number:
            inventories.add(int(number[1]))
    index = html.fromstring(cache.fetch(PUSHKIN + "collection/catalogue/index.php?lang=ru"))
    links = index.xpath('//a[starts-with(@href,"/data/cuneiforms/")]/@href')
    for link in links:
        number = re.search(r"/i2b_(\d+)/", link)
        if number and int(number[1]) in inventories:
            url = urljoin(PUSHKIN, link)
            row = parse_pushkin(cache.fetch(url), url, records)
            if row:
                yield row


def pushkin_history(records):
    """Museum's description of the limits of excavation provenance."""
    url = "https://cuneiform.pushkinmuseum.art/collection/history/index.php?lang=ru"
    for pid in records:
        yield {
            "source": "pushkin_history", "source_id": pid, "status": "asserted",
            "basis": "CDLI Pushkin collection, museum collection history",
            "url": url, "details": {
                "scope": "collection", "verified_on": "2026-12-26",
                "history": "The museum reports that its cuneiform collection lacks objects from official excavations with identified archaeological context. Its principal holdings derive from the collections of Nikolay Likhachev and Vladimir Golenishchev.",
                "digitisation": "The collection was photographed with multi-position lighting developed by EPOS. The museum described an internal archive and a public selection.",
                "digitisation_source": "https://iaassyriology.com/pushkin-state-museum/",
                "limit": "The history does not identify a particular dealer, collector or excavation for this object.",
            },
        }


def leiden(records):
    """Apply NINO's published 2024 custody policy by object class, with scope explicit."""
    url = "https://www.nino-leiden.nl/collections/de-liagre-bohl-collection"
    for pid, record in records.items():
        if not any(c["collection"]["collection"].startswith("de Liagre Böhl Collection")
                   for c in record["collections"]):
            continue
        shelfmark = re.search(r"\bLB \d+\b", record.get("museum_no") or "")
        if not shelfmark:
            continue
        kind = record["artifact_type"]["artifact_type"]
        materials = {m["material"]["material"] for m in record["materials"]}
        if kind in {"tablet", "tablet & envelope"} and materials == {"clay"}:
            repository = "Leiden University Libraries, Special Collections"
            since = "2024-02"
        elif kind == "cone" and materials == {"clay"}:
            repository = "Rijksmuseum van Oudheden, Leiden"
            since = "2024-05"
        else:
            continue
        yield {
            "source_id": pid, "source": "leiden", "status": "asserted",
            "basis": "CDLI collection and type, NINO collection custody policy",
            "url": url, "details": {
                "scope": "collection", "repository": repository, "since": since,
                "classification": kind, "verified_on": "2026-12-26",
                "applies_to": shelfmark[0],
                "locator": "Access to the collection",
            },
        }


def istanbul(records):
    """Historical collection context only. The report does not enumerate objects."""
    url = "https://dergipark.org.tr/tr/pub/turkarkeolojidergisi/article/1048222"
    report = {
        "key": "dergipark:1048222", "type": "collection_history",
        "title": "İstanbul Arkeoloji Müzeleri Tablet Arşivindeki Son Çalışmalar",
        "authors": "Muazzez Çığ and Hatice Kızılyay", "year": "1957",
        "designation": "Türk Arkeoloji Dergisi VII-2", "reference": "21–22",
        "url": "https://dergipark.org.tr/en/download/article-file/2158922#page=1",
    }
    for pid, record in records.items():
        number = record.get("museum_no") or ""
        if not re.fullmatch(r"Ist L \d+[ab]?", number):
            continue
        yield {
            "source_id": pid, "source": "istanbul", "status": "asserted",
            "basis": "CDLI Istanbul collection and Ist L inventory series",
            "url": url, "publications": [report], "details": {
                "scope": "collection", "collection_group": "Lagaş",
                "inventory_key": "https://www.assyriologie.uni-muenchen.de/personen/professoren/sallaberger/publ_sallaberger/wasa_schrakamp_2015_arcane1.pdf#page=12",
                "verified_on": "2026-12-26",
                "history": "Museum archivists report Tello excavation seasons of 1894, 1898 and 1900 (Sarzec) and 1903 and 1904 (Cros) for the group. They describe the numbered inventory, work on conservation, and sorting of 9,200 small Ur III tablets by content and year names.",
                "limit": "No individual excavation year or conservation status assigned.",
            },
        }


def strasbourg(records):
    """BNUS numbering and the Kocher bequest, from the library's fonds notice."""
    url = "https://ccfr.bnf.fr/portailccfr/ark:/16871/006FRFONDS-674821001-228"
    for pid, record in records.items():
        number = re.fullmatch(r"BNUS (\d+)", record.get("museum_no") or "")
        if not number or not 396 <= int(number[1]) <= 484:
            continue
        yield {
            "source": "strasbourg", "source_id": pid, "status": "asserted",
            "basis": "BNUS number in the library's Kocher inventory range 396–484",
            "url": url, "details": {
                "scope": "collection", "collection_group": "Kocher",
                "acquisition": "1970 bequest by Fritz Kocher's widow",
                "shelfmark_pattern": "Tab. Cun. {number}",
                "locator": "Informations sur le traitement",
                "verified_on": "2026-12-26",
                "history_url": "https://www.numistral.fr/fr/tablettes-cuneiformes",
            },
        }


def tcti_review(records):
    """Named case studies from Sallaberger's review of the Istanbul edition, p. 137."""
    url = "https://epub.ub.uni-muenchen.de/6413/1/6413.pdf#page=6"
    cattle = {620, 720, 740, 871, 876, 897, 899, 988}
    for pid, record in records.items():
        number = re.fullmatch(r"Ist L (\d+)", record.get("museum_no") or "")
        if not number or int(number[1]) not in cattle | {736}:
            continue
        value = int(number[1])
        note = ("Cattle account. The reviewer identifies round numeral impressions for herd stocks and horizontal wedges for outflows."
                if value in cattle else "The reviewer cites this object for different numerals marking classes of workers.")
        yield {
            "source": "tcti_review", "source_id": pid, "status": "asserted",
            "url": url, "basis": "Istanbul L inventory in the review",
            "publications": [{
                "key": "sallaberger:1992:tcti1", "type": "review",
                "authors": "Walther Sallaberger", "year": "1992",
                "title": "Review of Lafont and Yıldız, Tablettes cunéiformes de Tello au Musée d’Istanbul I",
                "designation": "Zeitschrift für Assyriologie 82", "reference": "p. 137" if value in cattle else "p. 137 n. 1",
                "url": url,
            }],
            "details": {"inventory": f"L. {value}", "commentary": note,
                        "file_sha256": "9e3d6784e87abcba904fefaca499ba7bde393ca3bf34032911c0b836992807d8"},
        }


def chester_beatty(records):
    """Digitization credit for the collection stated in the museum's annual report."""
    url = "https://chesterbeatty.ie/assets/uploads/2018/11/2014-Chester-Beatty-Annual-Report.pdf#page=29"
    for pid, record in records.items():
        number = re.fullmatch(r"CBL CT (\d{3})", record.get("museum_no") or "")
        if not number or not 1 <= int(number[1]) <= 144:
            continue
        yield {
            "source": "chester_beatty", "source_id": pid, "status": "asserted",
            "basis": "CDLI CBL CT inventory within the museum's stated digitisation range",
            "url": url, "details": {
                "scope": "collection", "inventory_range": "CBL CT 001–144",
                "digitisation_credit": "Klaus Wagensonner, University of Oxford, Cuneiform Digital Library Initiative",
                "digitisation_dates": "2014-08-20/2014-08-22",
                "locator": "Report of the Trustees 2014, p. 29, Digitisation of the Cuneiform Tablets",
                "verified_on": "2026-12-26",
            },
        }


def geneva(records):
    """Flag the possible inventory conflict in Cavigneaux's note, not a confirmed join."""
    url = "https://www.unige.ch/lettres/antic/application/files/5314/4101/7734/Orbis.pdf#page=7"
    for pid, record in records.items():
        if record.get("museum_no") != "MAH 16247":
            continue
        yield {
            "source": "geneva", "source_id": pid, "status": "candidate",
            "basis": "MAH 16247 cited in a footnote on literary documents",
            "url": url, "details": {
                "citation": "Antoine Cavigneaux, Fragments lexicaux et littéraires du Musée d’Art et d’Histoire de Genève, p. 65 n. 2",
                "reported_inventory": "MAH 16123 (+) 16247",
                "reference": "M. Jaques, ZA 94 (2004), 202–225",
                "verified_on": "2026-12-26",
            },
            "issues": [{"kind": "inventory_conflict",
                        "detail": "Literary citation conflicts with the administrative tablet MVN 02, 235. Verify inventory before assigning a join."}],
        }


def carmentis_index(cache, queries):
    for query in queries:
        url = urljoin(CARMENTIS, "en/catalog?q=" + query)
        seen = set()
        while url and url not in seen:
            seen.add(url)
            page = html.fromstring(cache.fetch(url).decode())
            for item in page.xpath("//*[@data-object-bookmark-page-value]"):
                number = item.get("data-object-bookmark-inventory-value")
                path = item.get("data-object-bookmark-page-value")
                if re.fullmatch(r"O\.\d+", number) and re.fullmatch(r"/en/catalog/\d+", path):
                    yield int(number[2:]), urljoin(CARMENTIS, path)
            next_pages = page.xpath("//a[@rel='next' and starts-with(@href,'/en/catalog?')]/@href")
            url = urljoin(CARMENTIS, next_pages[0]) if next_pages else None


def manifest_fields(node):
    return {entry["label"]["en"][0]: entry["value"].get("en", [])
            for entry in node.get("metadata", []) if entry["label"].get("en")}


def parse_carmentis(body, url, pid, inventory):
    manifest = json.loads(body)
    fields = manifest_fields(manifest)
    museum_no = fields["Inventory number"][0]
    if not re.fullmatch(r"O\.\d+", museum_no) or int(museum_no[2:]) != inventory:
        raise ValueError((url, museum_no, inventory))
    owner = fields["Owner"][0]
    if "Bruxelles" not in owner:
        raise ValueError((url, owner))
    obj = {"museum_no": museum_no, "collection": owner}
    for label, key in [("Material", "material"), ("Dimensions", "dimensions"),
                       ("Place", "provenience"), ("Collection name", "department")]:
        if fields.get(label):
            obj[key] = "; ".join(fields[label])
    resources = []
    for canvas in manifest.get("items", []):
        for page in canvas.get("items", []):
            for annotation in page.get("items", []):
                image = annotation.get("body", {})
                if image.get("type") != "Image" or annotation.get("motivation") != "painting":
                    continue
                resource = {"kind": "photo", "url": image["id"], "canvas": canvas["id"]}
                if canvas.get("rights"):
                    resource["rights"] = canvas["rights"]
                if canvas.get("requiredStatement"):
                    values = canvas["requiredStatement"]["value"]
                    resource["credit"] = " ".join(values.get("en") or values.get("none") or [])
                if canvas.get("label", {}).get("en"):
                    resource["label"] = canvas["label"]["en"][0]
                resources.append(resource)
    publications = []
    for name, entries in fields.items():
        if not name.startswith("References"):
            continue
        for entry in entries:
            fragment = html.fragment_fromstring(entry, create_parent="span")
            links = fragment.xpath(".//a[@href]")
            if not links:
                continue
            link = links[0]
            ref = {"key": "carmentis:" + link.get("href").split(":")[-1],
                   "url": link.get("href"), "designation": link.text_content().strip(),
                   "type": "museum_reference"}
            reference = (link.tail or "").strip(" ,")
            if reference:
                ref["reference"] = reference
            publications.append(ref)
    row = {
        "source_id": pid, "source": "carmentis", "status": "confirmed",
        "basis": "Unique MRAH inventory in IIIF manifest, ignoring leading zeros",
        "url": url, "object": obj,
        "identifiers": [{"scheme": "carmentis", "value": url.rsplit("/", 1)[-1], "url": url}],
        "details": {"manifest": manifest["id"], "sha256": hashlib.sha256(body).hexdigest(),
                    "date": fields.get("Date"), "title": fields.get("Title")},
    }
    if resources:
        row["resources"] = resources
    if publications:
        row["publications"] = publications
    places = fields.get("Place", [])
    if any(re.search(r"\b(?:Ur|Umma|Tell Djoha)\b", place) for place in places):
        row["issues"] = [{"kind": "provenience_review",
                          "detail": "Museum place differs from Girsu. Check site and geographic scope."}]
    return row


def carmentis(cache, records):
    wanted = {}
    for pid, record in records.items():
        number = re.fullmatch(r"MRAH O\.(\d+)", record.get("museum_no") or "")
        if number:
            index = int(number[1])
            if index in wanted:
                raise ValueError("Duplicate MRAH inventory")
            wanted[index] = pid
    links = {}
    for number, url in carmentis_index(cache, ["Girsu", "Tello", "cuneiform"]):
        if number in wanted:
            if number in links and url != links[number]:
                raise ValueError("Ambiguous Carmentis inventory")
            links[number] = url
    for number in sorted(wanted.keys() - links.keys()):
        matches = {url for n, url in carmentis_index(cache, [f"O.{number:05d}"]) if n == number}
        if len(matches) == 1:
            links[number] = matches.pop()
    for number, url in sorted(links.items()):
        page = html.fromstring(cache.fetch(url).decode())
        manifest_url = page.xpath("//*[@data-object-manifest-url-value]/@data-object-manifest-url-value")[0]
        if not manifest_url.startswith(CARMENTIS + "iiif/presentation/object/"):
            raise ValueError(manifest_url)
        yield parse_carmentis(cache.fetch(manifest_url), url, wanted[number], number)


def parse_commons(body, url):
    page = html.fromstring(body.decode())
    caption = " ".join(" ".join(page.xpath("//table[contains(@class,'fileinfotpl')]//text()")).split())
    inventories = {int(n) for n in re.findall(r"\bAO\s*(\d+)\b", caption)}
    if len(inventories) != 1:
        return None
    authors = set(page.xpath("//table[contains(@class,'fileinfotpl')]//a[starts-with(@href,'/wiki/User:')]/text()"))
    if not authors:
        authors = set(page.xpath("//td[@id='fileinfotpl_aut']/following-sibling::td[1]//text()"))
    authors = {a.strip().removeprefix("User:") for a in authors if a.strip()}
    if authors == {"Jastrow"} and "Marie-Lan Nguyen" in caption:
        authors = {"Marie-Lan Nguyen (Jastrow)"}
    if len(authors) != 1:
        return None
    licenses = page.xpath("//*[contains(@class,'licensetpl_link')]/text()")
    rights = [link for link in licenses if link.startswith("https://creativecommons.org/licenses/")]
    if not rights and "Public domain" in page.xpath("//*[contains(@class,'licensetpl_short')]/text()"):
        rights = ["Public domain"]
    if not rights:
        return None
    image = page.xpath("//div[@id='file']//a[starts-with(@href,'https://upload.wikimedia.org/')]/@href")
    if not image:
        return None
    return inventories.pop(), {
        "kind": "photo", "url": image[0].split("?")[0], "credit": authors.pop(),
        "rights": rights[0], "file_page": url,
        "sha256": hashlib.sha256(body).hexdigest(),
    }


def commons(cache, records):
    wanted = {}
    for pid, record in records.items():
        number = re.fullmatch(r"AO (\d+)", record.get("museum_no") or "")
        if number:
            wanted.setdefault(int(number[1]), []).append(pid)
    categories = ["Category:Girsu", "Category:Tablets_from_Girsu"]
    links = set()
    for name in categories:
        page = html.fromstring(cache.fetch(COMMONS + name).decode())
        for path in page.xpath("//a[starts-with(@href,'/wiki/')]/@href"):
            found = re.search(r"AO[_ ]?(\d+)", path)
            if not found or int(found[1]) not in wanted:
                continue
            if path.startswith("/wiki/Category:"):
                category = html.fromstring(cache.fetch(urljoin(COMMONS, path)).decode())
                links.update(category.xpath("//a[starts-with(@href,'/wiki/File:')]/@href"))
            elif path.startswith("/wiki/File:"):
                links.add(path)
    for path in sorted(links):
        url = urljoin(COMMONS, path)
        match = parse_commons(cache.fetch(url), url)
        if match:
            number, photo = match
            if len(wanted.get(number, [])) == 1:
                yield {"source_id": wanted[number][0], "source": "commons", "url": url,
                       "status": "asserted", "basis": "Unique Louvre AO inventory in Commons caption",
                       "resources": [photo]}


def heicubeda(records, data_path):
    """Use a locally supplied copy of HeiDATA's metadata file, never the large archives."""
    data = Path(data_path).read_bytes()
    checksum = hashlib.sha256(data).hexdigest()
    if checksum != "b8c2401477276486a298902b6b338080a0fdab436b463e78fabb1cbed6d01fa2":
        raise ValueError("Unexpected HeiCuBeDa database version")
    db = json.loads(data)
    landing = "https://doi.org/10.11588/data/IE8CCN"
    for pid, record in records.items():
        number = record.get("museum_no")
        if number not in db:
            continue
        item = db[number]
        info = item["from_gigamesh_info_file"]
        if info["hs_number"] != number:
            raise ValueError(number)
        archive = item["from_hilprecht3d"]
        old = "P" + archive["cdli_number"].zfill(6)
        indexed = item["from_cdli_search_view"]["cdli_number"]
        if indexed != pid:
            raise ValueError((number, indexed, pid))
        credit = "Hubert Mara, Heidelberg University. Hilprecht Collection, University of Jena. 3D source HAO, orientation Paul Victor Bayer."
        rights = "https://creativecommons.org/licenses/by-sa/4.0/"
        resources = []
        for suffix, kind, label in [
                ("X6APKT", "rendering", "MSII filter side views"),
                ("1WVMPF", "rendering", "Virtual-light side views")]:
            resources.append({"url": "https://doi.org/10.11588/DATA/IE8CCN/" + suffix,
                              "kind": kind, "label": label, "credit": credit, "rights": rights,
                              "archive_selector": number.replace(" ", "_") + "_HeiCuBeDa_"})
        resources.append({"url": landing, "kind": "model_3d", "credit": credit, "rights": rights,
                          "archive_member": info["output_filename"] + ".ply",
                          "label": "PLY mesh, bundle C"})
        row = {
            "source": "heicubeda", "source_id": pid, "url": landing,
            "basis": "Matching HS inventory and indexed CDLI number",
            "status": "confirmed", "object": {"museum_no": number,
                                             "collection": "Hilprecht Collection, University of Jena",
                                             "dimensions": {"bounding_box_cm": info["bounding_box_in_cm"]}},
            "details": {"scope": "object", "sha256": checksum,
                        "database": "https://doi.org/10.11588/DATA/IE8CCN/RTJRZS",
                        "documentation": "https://doi.org/10.11588/DATA/IE8CCN/ZAUSFA",
                        "dataset_version": "2.0", "archive_cdli_number": old,
                        "mesh_vertices": int(info["count_of_vertices"]),
                        "mesh_faces": int(info["count_of_faces"]),
                        "surface_area_cm2": info["area_in_cm2"],
                        "volume_cm3": info["volume_dx_in_cm3"]},
            "resources": resources,
        }
        if old != pid:
            row["status"] = "candidate"
            row["issues"] = [{"kind": "cdli_conflict", "detail": f"HAO gave {old}, CDLI index gave {pid}."}]
        yield row


def parse_ashmolean(body, inventory, pid):
    page = html.fromstring(body.decode())
    matches = []
    for item in page.xpath("//details[@class='object-overview']"):
        fields = {x.text_content().strip(" :"): x.getnext().text_content().strip()
                  for x in item.xpath(".//dt") if x.getnext() is not None}
        if fields.get("Collection") == "Ashmolean Museum" and fields.get("Object number") == inventory:
            matches.append((item, fields))
    if len(matches) != 1:
        return None
    item, fields = matches[0]
    landing = fields.get("Text") or ""
    match = re.fullmatch(r"https://collections\.ashmolean\.org/object/(\d+)", landing)
    if not match:
        return None
    public = item.xpath(".//a[starts-with(@href,'/objects/')]/text()")[0]
    license_text = item.xpath("normalize-space(.//p[strong[starts-with(.,'Use licence')]])")
    obj = {"museum_no": inventory, "collection": "Ashmolean Museum"}
    if fields.get("Responsible department/section"):
        obj["department"] = fields["Responsible department/section"]
    if fields.get("Place association") in {"find spot", "place of excavation"}:
        obj["provenience"] = fields["Associated place"]
    row = {
        "source": "ashmolean", "source_id": pid, "url": landing, "status": "asserted",
        "basis": "Unique Ashmolean accession by year and number in Museum Data Service",
        "identifiers": [{"scheme": "ashmolean", "value": match[1], "url": landing},
                        {"scheme": "museumdata_uk", "value": public.split("/")[-1], "url": public}],
        "object": obj, "details": {
            "source_record": public, "credit": "Ashmolean Museum via Museum Data Service",
            "rights": license_text.split(":")[-1].strip(),
            "sha256": hashlib.sha256(body).hexdigest(),
        },
    }
    if "al-Hiba" in obj.get("provenience", ""):
        row["issues"] = [{"kind": "provenience_review",
                          "detail": "Museum find spot is al-Hiba (Lagash). Check site and geographic scope."}]
    return row


def ashmolean(cache, records):
    for pid, record in records.items():
        number = re.fullmatch(r"Ashm (\d{4})-(\d+)([a-z]?)", record.get("museum_no") or "")
        if not number:
            continue
        inventory = f"AN{number[1]}.{int(number[2])}{number[3]}"
        row = parse_ashmolean(cache.fetch(MDS + inventory), inventory, pid)
        if row:
            yield row


def parse_mkgh(body, url, pid, expected):
    page = html.fromstring(body.decode())
    canonical = page.xpath("//link[@rel='canonical']/@href")[0]
    if canonical != url:
        raise ValueError((url, canonical))
    fields = {x.text_content().strip(): [v.text_content().strip() for v in x.getparent().xpath(".//div[@class='field__item']")]
              for x in page.xpath("//div[@class='field__label']")}
    inventory, *acquisition = fields["Inventarnummer"]
    if inventory.replace(".", "") != expected.replace(".", ""):
        raise ValueError((expected, inventory))
    role = "envelope" if "huelle" in url else "tablet"
    obj = {"museum_no": inventory, "collection": "Museum für Kunst und Gewerbe Hamburg",
           "department": fields["Sammlung"][0], "dimensions": fields["Maße"][0],
           "material": fields["Material/Technik"][0]}
    if acquisition:
        obj["acquisition"] = acquisition[0]
    resources = []
    rights = page.xpath("//*[contains(@class,'object-image__licence')]//a/@href")
    for path in page.xpath("//a[starts-with(@href,'/sites/default/files/externals/')]/@href"):
        resource = {"kind": "photo", "url": urljoin(url, path), "credit": obj["collection"],
                    "component": role}
        if rights:
            resource["rights"] = rights[0]
        resources.append(resource)
    return {
        "source": "mkgh", "source_id": pid, "url": url, "status": "confirmed",
        "basis": "CDLI MKGH key and museum component inventory",
        "object": obj, "resources": resources,
        "identifiers": [{"scheme": "mkgh", "value": url.rsplit("/", 1)[-1], "url": url}],
        "details": {"component": role, "sha256": hashlib.sha256(body).hexdigest(),
                    "production": fields["Herstellung"][0]},
    }


def mkgh(cache, records):
    for pid, record in records.items():
        parts = re.findall(r"\b(\d{4}\.\d+[ab]?)\b", record.get("museum_no") or "")
        for resource in record.get("external_resources", []):
            if resource["external_resource"].get("abbrev") != "MKGH":
                continue
            key = resource["external_resource_key"]
            inventory = key.split("/")[1]
            component = re.sub(r"\.([ab])$", r"\1", inventory)
            if component not in parts:
                raise ValueError((pid, component))
            url = "https://www.mkg-hamburg.de/sammlung/objekt/" + key
            yield parse_mkgh(cache.fetch(url), url, pid, component)


def rmo(cache, records):
    """Public RMO loan index. The institution documents this endpoint over HTTP."""
    origin = "http://api.rmo.nl:17521"
    url = origin + "/action=get&command=search&query=*%3DNINO&range=1-463&fields=*"
    file = cache.path / "nino.xml"
    if not file.exists():
        robots = cache.session.get(origin + "/robots.txt", timeout=30)
        robots.raise_for_status()
        rules = RobotFileParser()
        rules.parse(robots.text.splitlines())
        if not rules.can_fetch(USER_AGENT, url):
            raise PermissionError(url)
        time.sleep(max(3, rules.crawl_delay(USER_AGENT) or 0))
        response = cache.session.get(url, timeout=40)
        response.raise_for_status()
        file.write_bytes(response.content)
    body = file.read_bytes()
    root = etree.fromstring(body, parser=etree.XMLParser(resolve_entities=False, no_network=True))
    entries = root.xpath("//RMO_XML")
    if len(entries) != int(root.findtext("request/count")):
        raise ValueError("Incomplete RMO result")
    wanted = {}
    for pid, record in records.items():
        number = re.fullmatch(r"LB (\d+)", record.get("museum_no") or "")
        if number:
            wanted.setdefault(int(number[1]), []).append(pid)
    for item in entries:
        inventory = item.findtext("Inventarisnummer") or ""
        number = re.fullmatch(r"Brkl\.LB (\d+)", inventory)
        if not number or len(wanted.get(int(number[1]), [])) != 1:
            continue
        landing = item.findtext("europeana_isShownAt")
        yield {
            "source": "rmo", "source_id": wanted[int(number[1])][0], "status": "confirmed",
            "basis": "Unique LB inventory in the RMO NINO loan register", "url": landing,
            "object": {"museum_no": inventory, "collection": "Rijksmuseum van Oudheden, Leiden",
                       "department": item.findtext("Afdeling"), "acquisition": "Loan from NINO"},
            "identifiers": [{"scheme": "rmo", "value": item.findtext("recordnumber"), "url": landing}],
            "details": {"source_query": url, "sha256": hashlib.sha256(body).hexdigest(),
                        "credit": "Rijksmuseum van Oudheden, Leiden", "rights": item.findtext("dc_rights"),
                        "classification": item.findtext("objectsoort")},
        }


def write(rows, path):
    with open(path, "wb") as target, gzip.GzipFile(fileobj=target, mode="wb", mtime=0, filename="") as out:
        for row in sorted(rows, key=lambda x: (x["source_id"], x["url"])):
            out.write(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode() + b"\n")


def main():
    collections = {
        "ashmolean": "Ashmolean Museum",
        "carmentis": "Musées royaux d’Art et d’Histoire",
        "chester_beatty": "Chester Beatty Library",
        "commons": "Louvre Museum, Paris",
        "geneva": "Musée d'Art et d'Histoire, Geneva",
        "heicubeda": "Hilprecht Collection",
        "istanbul": "Arkeoloji Müzeleri, Istanbul",
        "leiden": "de Liagre Böhl Collection",
        "mkgh": "Museum für Kunst und Gewerbe",
        "pushkin": "Pushkin State Museum",
        "pushkin_history": "Pushkin State Museum",
        "rmo": "de Liagre Böhl Collection",
        "strasbourg": "Bibliothèque Nationale et Universitaire de Strasbourg",
        "tcti_review": "Arkeoloji Müzeleri, Istanbul",
    }
    parser = argparse.ArgumentParser()
    parser.add_argument("--cdli", required=True)
    parser.add_argument("--cache", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source", choices=collections, required=True)
    parser.add_argument("--hei-input", help="Local copy of HeiCuBeDa_B_Hilprecht_Database_240121.json")
    args = parser.parse_args()
    if args.source == "heicubeda" and not args.hei_input:
        parser.error("--hei-input is required with --source heicubeda")
    records = {pid: record for pid, record in corpus(args.cdli)
               if any(c["collection"]["collection"].startswith(collections[args.source])
                      for c in record["collections"])}
    cache = Cache(args.cache)
    sources = {"pushkin": lambda: pushkin(cache, records),
               "leiden": lambda: leiden(records), "istanbul": lambda: istanbul(records),
               "carmentis": lambda: carmentis(cache, records), "commons": lambda: commons(cache, records),
               "strasbourg": lambda: strasbourg(records), "tcti_review": lambda: tcti_review(records),
               "heicubeda": lambda: heicubeda(records, args.hei_input),
               "ashmolean": lambda: ashmolean(cache, records), "mkgh": lambda: mkgh(cache, records),
               "chester_beatty": lambda: chester_beatty(records), "geneva": lambda: geneva(records),
               "rmo": lambda: rmo(cache, records), "pushkin_history": lambda: pushkin_history(records)}
    rows = list(sources[args.source]())
    write(rows, args.output)
    print(len(rows), "records")


if __name__ == "__main__":
    main()
