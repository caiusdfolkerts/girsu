"""Source-local authoring helpers adapted from the Girsu V1 RecordBuilder.

The author selects all spans, roles, scopes and interpretations. The builder
has no queue or publication access and makes no scientific decisions.
"""
from copy import deepcopy
from hashlib import sha256
import re

from . import accounts, subtractions, validator
from .storage import check_header, decisions_for
from .validator.common import walk


def _version(original):
    if not isinstance(original, bytes):
        raise TypeError("Pass exact original bytes, including whitespace and line endings")
    return {"bytes": len(original), "sha256": sha256(original).hexdigest(),
            "encoding": "utf-8"}


def original_view(source_id, original, query=None):
    """Expose the complete witness, its physical lines and exact token matches."""
    version = _version(original)
    rows = [{"line": i, "raw": line, "tokens": validator.line_tokens(line)}
            for i, line in enumerate(validator.source_lines(original), 1)]
    matches = []
    if query is not None:
        needle = query.split() if isinstance(query, str) else list(query)
        if not needle or any(not t or re.search(r"\s", t) for t in needle):
            raise ValueError("Query must be a nonempty exact token sequence")
        for row in rows:
            tokens = row["tokens"]
            for start in range(len(tokens) - len(needle) + 1):
                end = start + len(needle)
                if tokens[start:end] == needle:
                    matches.append({"line": row["line"], "token_start": start,
                                    "token_end": end})
    return {"source_id": source_id, "source_version": version, "lines": rows,
            "complete_original_text": original.decode("utf-8"), "matches": matches}


class RecordBuilder:
    """Construct one V1 record from an explicitly supplied original."""

    def __init__(self, source_id, original, edition=None, document_type=None):
        self.original = original
        self.record = {
            "document": {
                "schema": "ur.source_record.v1", "id": "d1", "source_id": source_id,
                "source_version": _version(original), "edition": edition,
                "revision": 1, "supersedes": None, "document_type": document_type,
                "parts": [], "evidence": [], "dates": [], "purposes": [],
                "coverage": {"status": "partial", "gaps": []},
                "important_uncertainty": [],
            },
            "mentions": [], "relations": [], "entries": [], "qualifications": [],
            "reasoning": [],
        }
        self.lines = validator.source_lines(original)
        self._reserved_ids = set()
        self._id_suffix = ""
        self._witnesses = {}

    @classmethod
    def _for_edit(cls, record, original, *, namespace=None):
        """Add local anchors and qualifications to a bound revision in place."""
        doc = record["document"]
        validator._witness(doc, original)
        editor = cls(doc["source_id"], original)
        editor.record = record
        if namespace:
            editor._id_suffix = f"_{namespace}"
        # A hole in the current numbering may be occupied in an older version.
        prior = (doc.get("supersedes") or {}).get("sha256")
        binding, retired = decisions_for("retired_ids").get(doc["source_id"], (None, ()))
        if binding == prior:
            editor._reserved_ids.update(retired)
        return editor

    def original_view(self, query=None):
        return original_view(self.record["document"]["source_id"], self.original, query)

    def new_id(self, prefix):
        prefix += self._id_suffix
        if not re.fullmatch("[a-z][a-z0-9_]*", prefix):
            raise ValueError("Invalid ID prefix")
        existing = validator.local_index(self.record)
        n = 1
        while prefix + str(n) in existing or prefix + str(n) in self._reserved_ids:
            n += 1
        value = prefix + str(n)
        self._reserved_ids.add(value)
        return value

    def add(self, section, obj, prefix=None):
        obj = deepcopy(obj)
        if "id" not in obj:
            obj["id"] = self.new_id(prefix or section.rstrip("s"))
        if obj["id"] in validator.local_index(self.record):
            raise ValueError("ID already exists: " + obj["id"])
        owner = self.record["document"] if section in {
            "parts", "evidence", "dates", "purposes"
        } else self.record
        owner[section].append(obj)
        return obj["id"]

    def anchor(self, line, token_start, token_end, character_start=None, character_end=None):
        span = {"line": line, "token_start": token_start, "token_end": token_end}
        if character_start is not None or character_end is not None:
            span.update(character_start=character_start, character_end=character_end)
        return self.anchors([span])

    def anchors(self, spans):
        """Intern a single source-ordered selection, possibly across lines."""
        obj = {"spans": deepcopy(spans)}
        if not spans:
            raise ValueError("Empty evidence selection")
        validator.extract_evidence(obj, self.lines)
        for prior in self.record["document"]["evidence"]:
            if prior["spans"] == spans:
                return prior["id"]
        return self.add("evidence", obj, "ev")

    def supporting_anchor(self, source_id, source_version, spans, *, original):
        """Bind comparison evidence to a separate, explicitly supplied witness."""
        if source_id == self.record["document"]["source_id"]:
            raise ValueError("Use local evidence for the record's own source")
        if _version(original) != source_version:
            raise ValueError("Supporting source byte/hash mismatch")
        if not spans:
            raise ValueError("Empty supporting evidence selection")
        evidence = {"spans": deepcopy(spans)}
        lines = validator.source_lines(original)
        check_header(lines, source_id)
        validator.extract_evidence(evidence, lines)
        sources = self.record.setdefault("supporting_sources", [])
        # An editor may inherit a comparison before it receives the witness bytes.
        source = next((s for s in sources if s["source_id"] == source_id
                       and s["source_version"] == source_version), None)
        if source is None:
            source = {"id": self.new_id("support"), "source_id": source_id,
                      "source_version": deepcopy(source_version), "evidence": []}
            sources.append(source)
        self._witnesses[source_id, source_version["sha256"]] = original
        for prior in source["evidence"]:
            if prior["spans"] == spans:
                return prior["id"]
        evidence["id"] = self.new_id("external_ev")
        source["evidence"].append(evidence)
        return evidence["id"]

    def literal(self, evidence):
        index = validator.local_index(self.record)
        return "\n".join(validator.extract_evidence(index[e], self.lines) for e in evidence)

    def link(self, ref, role, evidence, **optional):
        return {"id": self.new_id("link"), "ref": ref, "role": role,
                "evidence": list(evidence), **optional}

    def mention(self, kind, evidence, part_id, search_form):
        return self.add("mentions", {"kind": kind, "literal": self.literal(evidence),
                                     "evidence": evidence, "part_id": part_id,
                                     "search_form": search_form}, "m")

    def native_unit(self, evidence):
        texts = {e: self.literal([e]) for e in evidence}
        return validator.native_term_id(evidence, texts)

    def native_unit_handle(self, evidence):
        return {"unit": self.native_unit(evidence), "unit_evidence": list(evidence)}

    def native_standard(self, evidence):
        return {"native_term_id": self.native_unit(evidence), "evidence": list(evidence)}

    def lexical_attribute(self, evidence):
        return {"value": self.native_unit(evidence), "evidence": list(evidence)}

    def item(self, type_id, designation):
        return {"id": self.new_id("item"), "type_id": type_id, "designation": designation,
                "native_term_id": None if designation is None else self.native_unit(designation)}

    def entry_attribute(self, entry_id, native_label, evidence, code=None):
        if entry_id not in {e["id"] for e in self.record["entries"]}:
            raise ValueError("entry_attribute requires an existing entry ID")
        return self.add("relations", {"type": "unclassified", "subject_id": entry_id,
                        "native_label": native_label, "evidence": list(evidence),
                        "value": {"code": code, "native_term": self.literal(evidence)}}, "rel")

    def action(self, type_id, state, evidence, native_label=None):
        value = {"id": self.new_id("action"), "type": type_id, "state": state,
                 "evidence": list(evidence)}
        if native_label is not None:
            value["native_label"] = native_label
        return value

    def term(self, evidence, unit, op="add", deleted=False, unit_evidence=None):
        if op not in ("add", "subtract", None):
            raise ValueError("term/op must be add, subtract or null")
        number = validator.written_coefficient(self.literal(evidence), unit)
        term = {"id": self.new_id("term"), "op": op, "unit": unit,
                "number": str(number) if number is not None else None, "evidence": list(evidence)}
        if unit_evidence is not None:
            term["unit_evidence"] = list(unit_evidence)
        if deleted:
            term["deleted"] = True
        return term

    def expression(self, rule, terms):
        if rule not in {"native_vector", "entity_count", "unresolved"}:
            raise ValueError("Unknown expression rule")
        return {"id": self.new_id("expr"), "rule": rule, "terms": deepcopy(terms)}

    def native_value(self, expression, dimension, standard_ref=None, native_standard=None):
        """Evaluate the selected rule exactly, without converting between units."""
        if standard_ref is not None and native_standard is not None:
            raise ValueError("Choose one standard binding")
        components = accounts.expression_components(expression)
        if components is None:
            return None
        result = {"dimension": dimension, "standard_ref": standard_ref,
                  "components": components}
        if native_standard is not None:
            result["native_standard"] = deepcopy(native_standard)
        return result

    def _held_standard(self, item, evidence, scope, standard_ref, native_standard):
        if scope is None:
            owners = [e["id"] for e in self.record["entries"]
                      if any(i["id"] == item["id"] for i in e.get("items") or [])]
            if len(owners) != 1:
                raise ValueError("Held amount requires an exact standard_scope")
            scope = owners[0]
        if native_standard is not None:
            ev = list(native_standard["evidence"])
            if native_standard != self.native_standard(ev):
                raise ValueError("Native standard differs from exact evidence")
            code, literal = "unclassified", self.literal(ev)
        else:
            definition = accounts.STANDARDS.get(standard_ref)
            if definition is None:
                raise ValueError("Unknown interpreted standard")
            ev, code, literal = list(evidence), standard_ref, definition["native_designation"]
            if literal not in self.literal(ev):
                raise ValueError("Held interpreted standard lacks exact evidence")
        relation = {"type": "unclassified", "subject_id": scope,
                    "native_label": "metrological_standard", "evidence": ev,
                    "value": {"code": code, "native_term": literal}}
        if not any({k: v for k, v in prior.items() if k != "id"} == relation
                   for prior in self.record["relations"]):
            self.add("relations", relation, "rel")

    def quantity(self, item, terms, evidence, *, rule, dimension, adopt, function="amount",
                 standard_ref=None, native_standard=None, geometric_axis=None, standard_scope=None):
        if not isinstance(adopt, bool):
            raise ValueError("quantity/adopt must be explicitly true or false")
        if standard_ref is not None and native_standard is not None:
            raise ValueError("Choose one standard binding")
        expression = self.expression(rule, terms)
        adopted = None
        if adopt:
            adopted = self.native_value(expression, dimension, standard_ref, native_standard)
            if adopted is None:
                raise ValueError("Cannot adopt an incomplete expression")
        elif native_standard is not None or standard_ref is not None:
            self._held_standard(item, evidence, standard_scope, standard_ref, native_standard)
        result = {"id": self.new_id("measure"), "subject_ref": item["id"],
                  "function": function, "evidence": list(evidence),
                  "expression": expression, "adopted": adopted}
        if geometric_axis is not None:
            result["geometric_axis"] = geometric_axis
        return result

    def quantity_panel(self, part_id, kind, evidence, quantities, *, action=None,
                       participants=None, dates=None, places=None, purposes=None):
        """One explicitly scoped entry with one item per supplied quantity."""
        if not quantities:
            raise ValueError("quantity_panel requires explicit quantities")
        entry = {"part_id": part_id, "kind": kind, "evidence": list(evidence),
                 "items": [], "measurements": [], "id": self.new_id("entry")}
        for source in quantities:
            spec = deepcopy(source)
            item = self.item(spec.pop("type_id"), spec.pop("designation"))
            if "attributes" in spec:
                item["attributes"] = spec.pop("attributes")
            entry["items"].append(item)
            entry["measurements"].append(self.quantity(item, standard_scope=entry["id"], **spec))
        for key, value in (("action", action), ("participants", participants),
                           ("dates", dates), ("places", places), ("purposes", purposes)):
            if value is not None:
                entry[key] = value
        return self.add("entries", entry)

    def qualify(self, targets, support, impact, text, evidence_refs, premise_refs=None,
                null_reason=None, supporting_evidence_refs=None, **optional):
        reason = {"evidence_refs": evidence_refs, "premise_refs": premise_refs or [], "text": text}
        if supporting_evidence_refs is not None:
            reason["supporting_evidence_refs"] = list(supporting_evidence_refs)
        rid = self.add("reasoning", reason, "reason")
        q = {"targets": targets, "support": support, "impact": impact,
             "reasoning_ref": rid, **optional}
        if null_reason is not None:
            q["null_reason"] = null_reason
        qid = self.add("qualifications", q, "q")
        self.refresh()
        return qid

    def coverage(self, status, gaps=None):
        self.record["document"]["coverage"] = {"status": status, "gaps": deepcopy(gaps or [])}

    def refresh(self):
        self.record["document"]["important_uncertainty"] = sorted(
            q["id"] for q in self.record["qualifications"]
            if q["support"] in {"ambiguous", "unresolved"} and q["impact"]
        )
        return self.record

    def validate(self, *, predecessor=None):
        """Return the complete mechanical report. No scientific verdict is implied."""
        from .validator import publication

        record = self.refresh()
        if record["document"]["supersedes"] is not None and predecessor is None:
            raise ValueError("A successor requires exact predecessor bytes")
        errors = validator.validate(record, self.original, witnesses=self._witnesses,
                                    predecessor=predecessor)
        if not isinstance(errors, list):
            raise ValueError("Malformed validator response")
        if not errors:
            errors.extend(publication.errors(record, self.original))
        return {"valid": not errors, "errors": errors}

    def build(self, *, predecessor=None):
        report = self.validate(predecessor=predecessor)
        if report["valid"] is not True or report["errors"] != []:
            raise ValueError(report["errors"])
        return deepcopy(self.record)

    def quantity_preflight(self):
        """Flag embedded subtraction for operand review, even when the net matches."""
        doc = self.record["document"]
        if doc["source_version"] != _version(self.original):
            raise ValueError("Preflight source binding mismatch")
        rows = []
        for path, obj in walk(self.record):
            if not {"op", "number", "unit", "evidence"} <= obj.keys():
                continue
            literal = " ".join(self.literal([ev]) for ev in obj["evidence"])
            unit = obj["unit"]
            if not subtractions.embedded(literal, unit):
                continue
            decoded = validator.written_coefficient(literal, unit)
            expected = str(decoded) if decoded is not None else None
            mismatch = obj["number"] is not None and obj["number"] != expected
            rows.append({
                "term_id": obj["id"], "record_path": "/" + "/".join(map(str, path)),
                "evidence_refs": list(obj["evidence"]), "literal": literal,
                "stored_number": obj["number"], "decoded_number": expected,
                "status": "coefficient_mismatch" if mismatch else "embedded_operator_review_required",
                "requires_explicit_operand_check": True, "scientific_adoption_inferred": False,
            })
        return {"source_id": doc["source_id"], "source_version": deepcopy(doc["source_version"]),
                "embedded_operator_terms": rows, "changes_applied": False}
