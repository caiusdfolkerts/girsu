"""Check the ORACC records for CDLI neighbours outside the Girsu population."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from . import oracc
from ..common import ROOT, compact


def collect(directory, args):
    targets = json.loads((directory/"cdli_targets.json").read_bytes())["targets"]
    result, totals = {}, {}
    projects = ["epsd2/catalogue"] + [p for p in oracc.HASHES if p.startswith("epsd2/admin/")]
    for project in projects:
        with ZipFile(oracc.archive_path(project, args)) as archive:
            timestamp, entries = oracc.selected(archive, project, targets)
            totals[project] = dict(members=len(entries), catalogue_timestamp=timestamp,
                                   sha256=oracc.HASHES[project])
            for pid, row in sorted(entries.items()):
                if row["id_text"] != pid:
                    raise ValueError(f"Different P number in {project} catalogue for {pid}")
                data = compact({k: row.get(k) for k in ("designation", "museum_no", "accession_no",
                                "excavation_no", "primary_publication", "provenience", "bdtns_id")})
                data.update(url=f"{oracc.HOST}/{project}/{pid}", project=project, status="asserted")
                if project.startswith("epsd2/admin/"):
                    doc = oracc.loads(archive.read(f"{project}/corpusjson/{pid}.json"))
                    counts = oracc.edition_stats(doc, pid, project)
                    resources = oracc.resources(project, pid, counts)
                    if resources:
                        data["resources"] = resources
                    data["edition_timestamp"] = doc["UTC-timestamp"]
                result.setdefault(pid, []).append(data)
    return dict(projects=totals, targets=result, checked=len(targets))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--ur3", type=Path)
    parser.set_defaults(download=False)
    args = parser.parse_args()
    evidence = ROOT/"evidence"
    result = collect(evidence, args)
    (evidence/"oracc_targets.json").write_text(json.dumps(result, indent=2, sort_keys=True,
                                                 ensure_ascii=False) + "\n")
    print(len(result["targets"]), result["checked"])
