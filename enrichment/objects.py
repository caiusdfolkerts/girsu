"""Readable object and document claims. Original observations remain in evidence.data."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
import re

from .acquire.ebl_dates import different_dynasty, ruler
from .acquire.measurements import UNCERTAIN, cased_report, distance, lengths, register_axes
from .common import CONFIDENCE, compact, encode, normalize
from .identifiers import inventory_status
from .reconcile import checked_envelope, scope_of, weaker


# Field order is also the display order. A provenance statement about modern
# ownership is different from an attribution to an ancient site.
OBJECT = """
    collection department museum_no accession_no excavation_no other_inventory museum_record
    catalogue_title artifact_type shape material material_analysis colour technique
    dimensions model_dimensions impression_dimensions
    size_class preservation
    seal_information seal_code authenticity object_note join_note description
    provenience provenience_note production_place excavation excavation_context date_discovered
    acquisition acquisition_context previous_collection collection_context acquisition_agent owner held_by
    location display_status subcollection
""".split()
DOCUMENT = """
    record_type retirement period date dates_referenced accounting_period alternative_years
    date_bce date_note year_name period_note authority_association language script
    script_period genre subgenre genre_note subject seal_owner sealing_official copy_note catalogue_note
""".split()
PRIORITY = """
    cdli louvre bm american_isac yale bdtns oracc ebl ebl_search factgrid
""".split()
# Historical sources with no historical scope on the row itself.
HISTORICAL = frozenset("""
    bm british british_review literature_pages istanbul_itt american_princeton
    american_haverford american_hss4 american_columbia american_eames american_hoffman
    american_arnold american_jaos american_nies american_lutz american_sta
    yale_delaporte yale_morgan yale_scheil yale_seals paris_janneau paris_tello europe_deonna
    istanbul_hilprecht istanbul_rt19 edition_sales edition_pinches europe_groningen
""".split())
# Explicit item links only. Some Yale identifiers point to IIIF metadata.
MUSEUMS = frozenset("""
    bm louvre isac_uuid princeton penn penn_museum pushkin yale_peabody
    carmentis nypl mkgh ashmolean rmo met_object toledo_emuseum loc_call_number
    limis mnw walters
""".split())
UNKNOWN = re.compile(r"(?:unknown(?: ruler)?|uncertain|unclear|unlocated|unkn\. prov\.|check|n/?a|n\.?d\.?|"
                     r"none|no year|undated|[?—–. -]+)", re.I)
INVENTORIES = {"museum_no", "accession_no", "excavation_no", "other_inventory"}
CAVEAT = re.compile(r"\?|\b(?:uncertain|unverified|doubtful|possibly|probably|possible|tentative)\b", re.I)


def _values(value):
    return value if isinstance(value, list) else (value,)


def _join(*parts, sep=", "):
    return sep.join(str(x).strip() for x in parts if x is not None and str(x).strip())


def _status(value):
    return value if value in CONFIDENCE else "asserted"


@dataclass(frozen=True)
class _Source:
    fields: dict
    aliases: dict
    cautions: set
    eid: int
    provider: str
    status: str
    scope: str
    historical: bool
    row: dict
    component: str | None = None
    measurements: tuple = ()

    def part(self, component, status="confirmed", scope="component"):
        return replace(self, component=component, scope=scope, status=weaker(self.status, status))

    def add(self, field, value, *, status="asserted", scope=None, historical=False, mm=None):
        """Coalesce exact claims only within the same effective status and scope."""
        if value is None:
            return
        if isinstance(value, list):
            for item in value:
                self.add(field, item, status=status, scope=scope, historical=historical)
            return
        if isinstance(value, dict):
            status = weaker(status, _status(value.get("status")))
            if value.get("uncertain"):
                status = weaker(status, "candidate")
            value = value.get("value", value.get("name"))
            if not value:
                return
        text = str(value).strip()
        if not text:
            return
        effective = weaker(self.status, status)
        if self.cautions and (
                (self.provider, field, text) in self.cautions or (self.provider, field, None) in self.cautions
                or (None, field, text.casefold()) in self.cautions):
            effective = weaker(effective, "candidate")
        if field != "museum_record":
            # A checked crosswalk never certifies the readings themselves.
            effective = weaker(effective, "asserted")
        if field in INVENTORIES:
            resolved = self.aliases.get((self.eid, field, text))
            if resolved:
                # The resolver can distinguish a rejected mark from an explicitly
                # corroborated alternative on the same record.
                effective = weaker(effective, resolved)
            effective = inventory_status({} if resolved else self.row,
                                         field if field != "other_inventory" else "museum_no", text, effective)
            if text.endswith(("+", "&")) or re.fullmatch(r".*\bxx\b\s*\??", text, re.I):
                effective = "unresolved"
        if field != "museum_record":
            # A bare X between slashes can be the Roman numeral for month 10.
            if UNKNOWN.fullmatch(text) or (
                field in ("date", "dates_referenced") and re.fullmatch(r"[\[\]Xx0./? –—-]+", text)
                and not re.fullmatch(r"-\s*/\s*[xX]\s*/\s*-", text)
            ):
                effective = "unresolved"
            elif CAVEAT.search(text):
                effective = weaker(effective, "candidate")
        if field == "collection" and re.fullmatch(r"(?:unknown(?:,\s*unknown)*|anonymous)", text, re.I):
            effective = "unresolved"

        scope = scope or self.scope
        historical = self.historical or historical
        if scope in ("record", "object", "item"):
            scope = "historical" if historical else None
        key = (text, effective, scope, self.component, historical,
               tuple(mm) if mm and effective == "asserted" else ())
        self.fields[field][key].add(self.eid)

    def transfer(self, obj, mapping, **context):
        for key, field in mapping.items():
            if key not in obj:
                continue
            status = _status(obj.get(key + "_status"))
            if obj.get("is_" + key + "_uncertain"):
                status = "candidate"
            self.add(field, obj[key], status=status, **context)


def _claims(field, rows):
    # A historical source repeating a current reading adds no variant.
    # Do not suppress a historical qualification or a component identification.
    current = {(value, status, scope, component, mm)
               for value, status, scope, component, historical, mm in rows if not historical}
    routes = set()
    components = {}
    if field == "museum_record":
        # A crosswalk to one member does not make its URL a record for the
        # entire assemblage. Prefer the observation naming that member.
        for value, _, scope, component, _, _ in rows:
            if scope == "component":
                route = value.partition("://")[2]
                components[route] = bool(component) or components.get(route, False)

    def order(key):
        value, status, _, component, historical, _ = key
        return CONFIDENCE.index(status), historical, bool(component), value.startswith("http://")

    for key in sorted(rows, key=order):
        value, status, scope, component, historical, mm = key
        if historical and (value, status, None if scope == "historical" else scope, component, mm) in current:
            continue
        if field == "museum_record":
            # The full set of attributed URL forms remains in identifiers.
            route = value.partition("://")[2]
            if route in components and (scope != "component" or (components[route] and not component)):
                continue
            if (route, component) in routes:
                continue
            routes.add((route, component))
            if scope == "component" and not component:
                # The registration URL can be the only indication of the part.
                # Do not supply a museum mark from another observation.
                component = value.rstrip("/").rsplit("/", 1)[-1]
        yield compact(dict(value=value, status=status, evidence=sorted(rows[key]),
                           scope=scope, component=component,
                           historical=True if historical and scope != "historical" else None,
                           mm=list(mm)))


def _dimension_text(value):
    """Preserve strings and display structured measurements with the named axes."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):  # Louvre. Preserve repeated axes and the museum's order.
        return _join(*(_join(v.get("type"), v.get("anteriorPrecision"),
                             v.get("displayDimension") or _join(v.get("value"), v.get("unit"), sep=" "),
                             v.get("posteriorPrecision"), v.get("note"), sep=" ") for v in value))
    parts = []
    order = ("height", "length", "width", "thickness", "depth", "diameter")
    for key in sorted(value, key=lambda k: order.index(k.split("_")[0]) if k.split("_")[0] in order else len(order)):
        if key in ("unit", "reported_unit", "source", "url", "catalogue_year", "axes"):
            continue
        raw = value[key]
        name, _, suffix = key.rpartition("_")
        if suffix in ("cm", "mm"):
            unit = suffix
        else:
            name = key
            unit = value.get("unit")
        if isinstance(raw, dict):
            unit, raw = raw.get("unit"), raw.get("value")
        if key == "reported_values":
            unit = value.get("reported_unit")
        amount = _join(*_values(raw), sep=" × " if key in ("values_mm", "reported_values", "bounding_box_cm") else " / ")
        parts.append(_join(name.replace("_", " "), amount, unit, sep=" "))
    if value.get("reported_unit") and value.get("reported_unit") != "mm" and "reported_values" not in value:
        parts.append("reported in " + value["reported_unit"])
    return _join(*parts)


def _bdtns_parts(value):
    """Split only explicit tablet/case labels, retaining the supplied forms."""
    if not isinstance(value, str) or not re.search(r"tab|case", value):
        return
    if pair := re.fullmatch(r"(tab\.: [\d×]+) (env\.: [\d×]+)", value):
        return [("tablet", pair[1]), ("envelope", pair[2])]
    parts = []
    for text in re.split(r"\s*(?:;|/)\s*", value):
        if re.fullmatch(r"[\d×]+(?:: tab\.|\s*\(tabl?\.?\))", text):
            part = "tablet"
        elif re.fullmatch(r"[\d×]+(?:: env\.|\s*\(env\.(?: frag\.)?\))", text):
            part = "envelope fragment" if "frag." in text else "envelope"
        elif re.fullmatch(r"\(case\) [\d×,]+", text):
            part = "case"
        elif re.fullmatch(r"[\d×,]+", text):
            part = "part not specified"
        else:
            return
        parts.append((part, text))
    if any(part != "part not specified" for part, _ in parts):
        return parts


def _measurement_reviews(evidence):
    return tuple(item for e in evidence if e["source"] == "measurement_audit"
                 for item in e["data"].get("details", {}).get("readings", ())
                 if item.get("status") == "candidate" or item.get("part_note"))


def _measurement_review(source, value):
    """Match the exact observation. Do not spread an objection across the dossier."""
    for item in source.measurements:
        if item.get("museum_no") != source.row.get("object", {}).get("museum_no"):
            continue
        if (item["source"] == source.provider and item.get("url") == source.row.get("url")
                and item["original"] == value):
            return item
        if (source.provider == "history" and item["source"] == "cdli" and item.get("museum_no")
                and isinstance(value, dict) and isinstance(item["original"], dict)):
            # Only the very same mark, axes and numbers in the earlier CDLI
            # record. An unstated unit remains unstated.
            axes = {k: str(v).removesuffix(".0") for k, v in item["original"].items() if k != "unit"}
            if value == axes:
                return item


def _separate_axis(value, axis):
    """Preserve the supplied unit and names. Unlabelled sides keep their positions."""
    position = {"first": 0, "height": 0, "width": 1, "thickness": 2}[axis]
    if isinstance(value, str):
        if not (m := re.fullmatch(r"([\d.]+)\s*[x×]\s*([\d.]+)\s*[x×]\s*([\d.]+)\s*(mm|cm)?", value, re.I)):
            return
        value = dict(zip(("first figure", "second figure", "third figure"), m.groups()[:3]))
        if m[4]:
            value["unit"] = m[4]
    if isinstance(value, dict):
        names = [k for k in ("height", "length", "width", "thickness",
                              "first figure", "second figure", "third figure") if k in value]
        if len(names) == 3:
            disputed = names[position]
            return ({k: v for k, v in value.items() if k != disputed},
                    {k: v for k, v in value.items() if k in ("unit", disputed)})


def _measure(source, value, status="asserted"):
    if not value:
        return
    if isinstance(value, list) and isinstance(value[0], str):
        for part in value:
            _measure(source, part, status)
        return
    if isinstance(value, dict) and value.get("measured_part"):
        source = source.part(_join(source.component, value["measured_part"]))
    details = source.row.get("details", {})
    if source.provider == "american_haverford" and isinstance(value, str):
        if pair := re.fullmatch(r"tablet (.+ in), case (.+ in)", value):
            _measure(source.part(_join(source.component, "tablet")), pair[1], status)
            case = "length " + pair[2] if "×" not in pair[2] else pair[2]
            _measure(source.part(_join(source.component, "case")), case, status)
            return
        if (axes := register_axes(value, details)) and value.endswith(" in"):
            text = _join(*(f"{k} {v.strip()} in" for k, v in zip(axes, value[:-3].split("×"))))
            source.add("dimensions", text, status=status, mm=lengths(value))
            return
    if source.provider == "literature_pages" and (case := cased_report(value, details)):
        source = replace(source, scope=case[0])
    if review := _measurement_review(source, value):
        if note := review.get("part_note"):
            source = replace(source, scope=note)
        if (axis := review.get("disputed_axis")) and (split := _separate_axis(value, axis)):
            _measure(source, split[0], status)
            _measure(source, split[1], "candidate")
            return
        if review.get("status") == "candidate":
            status = weaker(status, "candidate")
    if source.provider == "bdtns" and isinstance(value, str):
        if value == "Edinburgh 04":
            source.add("object_note", "BDTNS Measurements field reads “Edinburgh 04”.", status="unresolved")
            return
        if parts := _bdtns_parts(value):
            for label, text in parts:
                source.part(label).add("dimensions", text + " (unit unstated)", status=status)
            return
        if re.search(r"×(?:[lI]\d|X+|×)", value):
            # Retain missing positions and apparent letter forms without
            # substituting digits from another catalogue.
            status = weaker(status, "candidate")
    text = _dimension_text(value)
    mm = lengths(value)
    if isinstance(value, list) and mm:
        # lengths() uses canonical axis order for the cross-check. The display
        # follows the museum's order, even where it differs.
        mm = [distance(axis) for axis in value]
    if source.provider in ("bdtns", "history", "specialist_aggt", "relations") and not mm and not re.search(
            r"(?:mm|cm|in)\b|unit unstated", text, re.I):
        text += " (unit unstated)"
    field = "model_dimensions" if source.provider == "heicubeda" else "dimensions"
    source.add(field, text, status=status, mm=mm)


def _acquisition(source, raw):
    for event in _values(raw):
        if not isinstance(event, dict):
            source.add("acquisition", event)
            continue
        if source.provider == "louvre":
            dates = [_join(d.get("type"), d.get("value"), sep=" ") for d in event["dates"]]
            source.add("acquisition", _join(event.get("mode"), event.get("doubt"), *dates))
            continue
        parts = []
        for field in ("method", "date", "year", "from", "supplier", "intermediaries", "donor",
                      "gift_date", "registration_date", "inventory_range", "previous_collection",
                      "earlier_purchase", "possible_earlier_purchase"):
            if field in event:
                label = "" if field in ("date", "year", "method") else field.replace("_", " ")
                parts.append(_join(label, _join(*_values(event[field])), sep=" "))
        source.add("acquisition_context" if event.get("scope") else "acquisition",
                   _join(*parts), scope=event.get("scope"))


def _preservation(value):
    if not isinstance(value, dict):
        return value
    return _join(value.get("artifact_preservation"), value.get("object_preservation"),
                 value.get("condition_grade"), value.get("surface_preservation") and
                 "surface " + value["surface_preservation"],
                 value.get("condition_description"), _join(*value.get("reported", ())),
                 *("fired " + date for date in _values(value.get("fired_dd_mm_yyyy")) if date))


COMMON = dict(collection="collection", department="department", museum_no="museum_no",
              accession_no="accession_no", excavation_no="excavation_no",
              artifact_type="artifact_type", object_type="artifact_type", shape="shape",
              colour="colour", material_color="colour", technique="technique",
              size_class="size_class", seal_information="seal_information", seal="seal_information",
              artifact_comments="object_note", artifact_type_comments="object_note",
              object_remarks="object_note", production_place="production_place",
              date_discovered="date_discovered", current_location="location", held_by="held_by",
              owner="owner", genre="genre", period_comments="period_note",
              period_remarks="period_note", provenience_remarks="provenience_note")


def _physical(source, obj, details, issues):
    if source.provider == "louvre" and obj.get("current_location") == "non exposé":
        source.add("display_status", obj["current_location"])
        obj = {k: v for k, v in obj.items() if k != "current_location"}
    source.transfer(obj, COMMON)
    if source.provider != "louvre":
        source.transfer(obj, {"material": "material", "type": "artifact_type"})
    period = "candidate" if obj.get("period_comments") or obj.get("is_period_uncertain") else "asserted"
    source.add("period", obj.get("period"), status=weaker(period, _status(obj.get("period_status"))))
    if obj.get("provenience_comments") != obj.get("acquisition"):
        source.add("provenience_note", obj.get("provenience_comments"))
    place = details.get("provenience_basis")
    if isinstance(place, dict) and place.get("excavation_verified") is False:
        source.add("provenience", obj.get("provenience"), scope="group", status="candidate")
        source.add("provenience_note", place.get("scope"), scope="group")
    else:
        source.transfer(obj, {"provenience": "provenience"})
    if obj.get("has_fragments"):
        source.add("object_note", "Fragments reported")
    if obj.get("is_artifact_fake"):
        source.add("authenticity", "Flagged as fake")
    for color in obj.get("material_colors", ()):
        source.add("colour", color["material_color"]["material_color"])
    source.add("preservation", _preservation(obj.get("preservation")))
    if source.provider != "louvre":
        source.add("description", obj.get("description"))

    if acquisition := obj.get("acquisition"):
        event = replace(source, status=weaker(source.status, _status(obj.get("acquisition_status"))))
        if "cbt_purchase_range_conflict" in issues:
            event = replace(event, status=weaker(event.status, "candidate"))
        if source.provider in ("europe_mah", "europe_ctpsm") and details.get("inventory_range"):
            event.add("acquisition_context", _join(acquisition, "range " + details["inventory_range"]),
                      scope="inventory_range")
        elif source.provider == "literature_pages" and details.get("attribution_scope"):
            event.add("acquisition_context", acquisition, scope=details["attribution_scope"])
        elif source.provider in ("europe_rouen", "europe_limis", "europe_truro", "aula_orientalis",
                                 "europe_groningen"):
            event.add("acquisition_context", acquisition, scope="collection")
        else:
            _acquisition(event, acquisition)

    status = _status(obj.get("dimensions_status"))
    if issues & UNCERTAIN:
        status = "candidate"
    scope = (details.get("measurement_scope") or details.get("dimensions_scope")
             or details.get("printed_dimensions_scope"))
    measured = source
    if scope in ("closed envelope", "tablet", "envelope", "part not specified"):
        measured = source.part(_join(source.component, scope))
    elif scope:
        # A qualification of the dimensions need not name a separate part.
        measured = replace(source, scope=scope)
    if source.provider == "louvre" and source.scope == "component":
        axes = [item["type"] for item in obj.get("dimensions", ())]
        if len(axes) > len(set(axes)):
            # The museum can list the measurements together under a single
            # entry. The order of the repeated axes gives no reliable pairing.
            ark = source.row.get("url", "").rsplit("/", 1)[-1]
            measured = source.part(_join(ark, "parts unspecified"), "candidate", "combined report")
    if source.provider == "aula_orientalis" and details.get("parts"):
        for item in details["parts"]:
            part = source.part(_join(item.get("label"), item["part"], sep=" "))
            part.add("dimensions", item["dimensions"] + " (unit unstated)")
            part.add("preservation", item.get("state"))
            if attached := item.get("reverse_attached_to"):
                part.add("object_note", "Reverse attached to " + attached)
            if visible := item.get("visible_face"):
                part.add("object_note", "Visible face " + visible)
            if "sealed" in item:
                part.add("seal_information", _join("sealed" if item["sealed"] else "unsealed",
                                                   item.get("sealing_stage"), sep=" "))
    else:
        _measure(measured, obj.get("dimensions"), status)
    if envelope := obj.get("envelope_dimensions") or details.get("envelope_dimensions"):
        _measure(source.part(_join(source.component, "envelope")), envelope)


def _cdli(source, row, details, issues):
    designation = row.get("designation", "")
    schemes = {item["scheme"] for item in row.get("identifiers", ())}
    if "cdli_seal" in schemes:
        if "(composite)" in designation:
            source.add("record_type", "Composite seal")
        elif "(physical)" in designation:
            source.add("record_type", "Physical seal")
        else:
            source.add("record_type", "Seal record")
    elif "cdli_composite" in schemes:
        source.add("record_type", "Composite text")
    if target := details.get("direct_check", {}).get("target"):
        # The destination may be outside the corpus. Never use its object.
        source.add("retirement", "CDLI redirects to " + target, status="confirmed")
    if row.get("object", {}).get("is_school_text"):
        source.add("genre", "School text")
    source.add("language", details.get("languages"))
    for genre in details.get("genres", ()):
        source.add("genre", genre)
        source.add("genre_note", genre.get("comments"))
    dates = details.get("dates", ())
    truncated = "cdli_possible_date_truncation" in issues
    # A question mark in the literal qualifies the literal. A flag on
    # a shared table row cannot qualify a particular ruler, year or month.
    source.add("dates_referenced", details.get("dates_referenced"),
               status="candidate" if truncated else "asserted")
    for date in dates:
        if not details.get("dates_referenced"):
            source.add("dates_referenced", _join(
                *(_join(field, date.get(field + "_no"), sep=" ")
                  for field in ("month", "day") if date.get(field + "_no"))), status="candidate")
        remark = date.get("day_remarks")
        if date.get("is_uncertain") or remark:
            # CDLI reuses date-table IDs even across different ruler names
            # and calendar forms. Keep this note off the tablet's date.
            scope = "CDLI date table"
            if date.get("id") is not None:
                scope += " " + str(date["id"])
            note = _join("Uncertainty flag" if date.get("is_uncertain") else None, remark)
            source.add("date_note", note, scope=scope, status="candidate")
    if truncated:
        source.add("date_note", "Possible truncation of the CDLI date field", status="candidate")


def _ebl_date(source, date, field, uncertain=False):
    """Keep the supplied calendar, flag each part, and use eBL's own king lookup."""
    parts = []
    for name in ("king", "year", "month", "day"):
        part = date.get(name, {})
        flags = [label for key, label in (("isIntercalary", "intercalary"),
                                          ("isBroken", "broken"), ("isUncertain", "uncertain"))
                 if part.get(key)]
        if part.get("isUncertain") or part.get("isBroken"):
            uncertain = True
        if part.get("value") or flags:
            parts.append(_join(name, part.get("value"), *flags, sep=" "))
    calendar = date.get("ur3Calendar")
    suffix = calendar and calendar + " calendar"
    if not date.get("king", {}).get("value") and (name := ruler(date)):
        # A qualification of the original date, e.g. an unmatched case
        # reporting year 47, still applies with the ruler displayed.
        if (source.provider, field, _join(*parts, suffix)) in source.cautions:
            uncertain = True
        if parts and parts[0].startswith("king "):
            parts[0] = parts[0].replace("king ", "king " + name + " ", 1)
        else:
            parts.insert(0, "king " + name)
    if parts:
        source.add(field, _join(*parts, suffix), status="candidate" if uncertain else "asserted")


def _ebl(source, details, key, superseded):
    source.add("subcollection", details.get("subcollection"))
    script = details.get("script", {})
    if script.get("period") not in (None, "None"):
        source.add("script_period", script["period"],
                   status="candidate" if script.get("uncertain") else "asserted")
    for genre in details.get("genres", ()):
        source.add("genre", _join(*genre["category"], sep=" / "),
                   status="candidate" if genre.get("uncertain") else "asserted")
    if date := details.get("date"):
        # A search result can repeat the same structured date without the
        # description. A different fragment or changed date stays independent.
        signature = (key, encode(date))
        if (source.provider, "description_date", key) in source.cautions:
            superseded.add(("date", *signature))
        if source.provider == "ebl" and (note := details.get("described_date")):
            role = note["role"]
            status = "asserted" if role in ("year", "writing", "account", "event") else "candidate"
            field = "dates_referenced" if role == "event" else "date_note"
            source.add(field, f"eBL {key} description gives {note['reading']}", status=status)
            if status == "candidate" or role in ("event", "account"):
                superseded.add(("account" if role == "account" else "date", *signature))
        account = ("account", *signature) in superseded
        uncertain = account or ("date", *signature) in superseded or bool(different_dynasty(details))
        date_source = source
        if source.provider == "ebl" and source.scope == "record":
            superseded.add(("record_date", *signature))
        elif (source.provider == "ebl_search" and source.scope == "eBL " + key
              and ("record_date", *signature) in superseded):
            # One qualified date, two observations. Keep weaker search
            # matches visibly separate when the direct reading is accepted.
            date_source = replace(source, scope="record" if uncertain else "eBL search " + key)
        _ebl_date(date_source, date, "dates_referenced" if account else "date", uncertain=uncertain)
    for date in details.get("dates_in_text", ()):
        _ebl_date(source, date, "dates_referenced")


def _louvre(source, obj, details):
    index = details.get("index", {})
    source.transfer(index, dict(inscriptionLanguage="language", inscriptionType="genre",
                                inscriptionWritingSystem="script"))
    source.add("provenience", obj.get("provenance"))
    title = obj.get("type")
    kinds = [i["value"] for i in index.get("denomination", ()) if not i["value"].isdigit()]
    if title and kinds and title not in kinds and ";" not in title:
        source.add("catalogue_title", title)
        source.add("artifact_type", kinds)
    else:
        source.add("artifact_type", title or kinds)
    # Separate the museum's physical description from the inscription field.
    # Keep meaningful French wording, excluding boilerplate and repeated types.
    repeated = {"document écrit", "inscription", "empreinte de sceau", *(v.casefold() for v in kinds)}
    for line in obj.get("description", "").splitlines():
        label, _, text = line.partition(" : ")
        if label == "Décor":
            text = " ; ".join(s for s in text.split(" ; ") if s.casefold() not in repeated)
        elif label != "Précision sur l'objet":
            continue
        if text.strip().casefold() not in repeated:
            source.add("description", text)
    for line in obj.get("material", "").splitlines():
        if line.startswith("Technique : "):
            source.add("technique", line.removeprefix("Technique : "))
        else:
            source.add("material", line.removeprefix("Matériau : "))
    for entry in obj.get("date_created", ()):
        years = _join(entry.get("startYear"), entry.get("endYear"), sep=" to ")
        source.add("date", _join(entry.get("text"), years, entry.get("imprecision"), entry.get("doubt")))
    for person in obj.get("previous_owner", ()):
        # This list includes excavators as well as previous owners.
        source.add("acquisition_agent", "".join(person.get(k, "") for k in ("value", "role", "note")))
    for entry in details.get("numbers", ()):
        if entry["type"] == "N° de fouille":
            source.add("excavation_no", entry["value"])
        elif entry["type"] == "Autre numéro d'inventaire":
            disputed = any(i["kind"] == "possible_duplicate_mark" and i.get("value") == entry["value"]
                           for i in source.row.get("issues", ()))
            source.add("other_inventory", entry["value"], status="candidate" if disputed else "asserted")
    if "empreinte de sceau" in (item.get("value") for item in index.get("description", ())):
        source.add("seal_information", "empreinte de sceau")


def _isac(source, details):
    source.transfer(details, dict(classification="artifact_type", inscription_type="genre", script="script"))
    register = details.get("legacy_tablet_register", {})
    legacy = replace(source, historical=True)
    legacy.transfer(register, {"Provenience": "provenience", "Period": "period",
                               "Acquisition": "acquisition", "Sealed": "seal_code"})
    if register.get("City") and register["City"] != register.get("Provenience"):
        legacy.add("provenience_note", "Register city " + register["City"])
    keys = [k for k in ("Reign", "Regnal Year", "Month", "Day") if k in register]
    unknown = all(register[k] in ("damaged", "omitted", "unverified", "No date") for k in keys)
    legacy.add("date", _join(*(_join(k, register[k], sep=" ") for k in keys)),
               status="unresolved" if unknown else "asserted")


def _itt(source, details):
    for item in details.get("components", ()):
        ref = item.get("corroborating_reference") or item.get("number")
        sub = source.part(ref, item["status"]) if source.scope == "component" else replace(
            source, status=weaker(item["status"], source.status))
        if entry := item.get("entry"):
            sub.transfer(entry, dict(form="artifact_type", subject_gloss="subject", period_in_entry="period",
                                     reported_condition="preservation", seal_features="seal_information"))
            if entry.get("seal_described"):
                sub.add("seal_information", "Seal described")
            if entry.get("dimensions"):
                _measure(sub, entry["dimensions"])
            if transfer := entry.get("transfer"):
                sub.add("acquisition", _join("Transfer to " + transfer["destination"],
                                             transfer.get("recipient"), transfer.get("decree_date")))
        for history in _values(item.get("inventory_history")):
            if not history:
                continue
            group = sub.part(ref, item["status"], "inventory_range")
            report = _join(history.get("excavator"), history.get("campaign_year"),
                           history.get("consignment"), history.get("attribution"),
                           history.get("exceptions"), history.get("year_discrepancy"))
            if report:
                group.add("excavation_context", _join("ITT " + history["part"], history.get("inventory_range"), report))
        if seal := item.get("seal_report"):
            sub.add("seal_information", _join(seal.get("presence"), seal.get("basis")),
                    scope="inventory_range" if seal.get("basis") == "listed interval" else None)


def _register(source, details):
    """Keep parts of an object distinct from parts of a publication."""
    for entry in details.get("register", ()):
        if source.provider == "american_hss4":
            sub = source.part(entry["component"]) if entry.get("component") else source
            sub.add("museum_no", entry.get("museum_number"))
            # The column has no printed unit. The adapter supplies a
            # qualified suggestion, not a basis for metric conversion.
            if size := entry.get("size"):
                sub.add("dimensions", _join(size, details.get("unit_note")), status="candidate")
        else:
            sub = source.part("HLC " + entry["number"]) if source.scope == "component" else source
            sub.transfer(entry, EARLIER)
            _measure(sub, entry.get("dimensions"))
    if synopsis := details.get("synopsis"):
        source.transfer(synopsis, EARLIER)
        source.add("artifact_type", synopsis.get("form"))
        if seal := synopsis.get("seal"):
            count = str(seal["impressions"]) + " impressions" if "impressions" in seal else None
            source.add("seal_information", _join(count, seal.get("condition"), seal.get("observation")),
                       scope=seal.get("scope"))
            source.add("seal_owner", seal.get("legend_owner"), scope=seal.get("scope"))
    for entry in details.get("components", ()):
        sub = source.part("OTR " + str(entry["number"]))
        sub.transfer(entry, EARLIER)
        sub.add("preservation", entry.get("preservation"))
        _measure(sub, entry.get("dimensions"))


def _notes(source, details):
    """Source wording, not new join, ownership or duplication assertions."""
    for kind, field in (("case_references", "object_note"), ("join_statements", "join_note"),
                        ("cast_notes", "object_note"), ("physical_observations", "object_note"),
                        ("documentary_markers", "copy_note")):
        for item in details.get(kind, ()):
            if item.get("kind") == "fragments_flag":
                continue  # displayed directly from CDLI
            if kind == "physical_observations" and item["source_field"] in (
                    "condition_description", "artifact_comments", "artifact_type_comments"):
                continue  # covered in the full condition or object note
            target = "authenticity" if item.get("kind") == "authenticity_question" else field
            excerpt = _join(item.get("publication"), item["evidence"], sep=" ")
            status = item.get("status", "asserted")
            source.add(target, excerpt, status=item.get("counterpart", status))
    for item in details.get("supplementary_dimensions", ()):
        part = item.get("part")
        sub = source.part(part) if part else source
        _measure(sub, item["evidence"], item["status"])


# Selected fields in catalogue and edition records. No broad match on "date",
# "type" or "place" — these may instead refer to publication or photography.
DETAILS = dict(
    period="period", language="language", genre="genre", subgenre="subgenre",
    object_type="artifact_type", artifact_type="artifact_type", form="shape",
    production_place="production_place", manufacture_location="production_place",
    writing_system="script", script_style="script", type_of_work="genre",
    production_period_culture="period", production_date="date", authority_association="authority_association",
    accounting_period="accounting_period", alternative_years="alternative_years",
    date_of_origin="date", date_original="date", date_literals="date", date_bce="date_bce",
    date_bce_as_published="date_bce", date_as_printed="date",
    date_as_read="date", date_as_cited="date", date_in_edition="date", date_in_study="date",
    heading_date="date", entry_date="date", museum_date="date", catalogue_date="date",
    catalogue_date_as_printed="date", list_date="date", study_date="date", objectDate="date",
    date_note="date_note", date_remarks="date_note", chronology_note="date_note",
    date_scope="date_note", date_qualification="date_note",
    additional_date_in_text="dates_referenced", subgenre_remarks="genre_note",
    reported_find_date="date_discovered", physical_notes="object_note",
    seal_description="seal_information", seal_condition="seal_information",
    seal_impressions="seal_information", catalogue_document_type="genre",
    seal_report="seal_information", reported_seal_owner="seal_owner",
    seal_owner_as_published="seal_owner", seal_owner_as_read_by_toscanne="seal_owner",
    seal_owner_as_read_by_legrain="seal_owner", sealing_official="sealing_official",
    catalogue_genre="genre", catalogue_type="genre", document_description="subject",
    carrier_note="object_note", envelope_note="object_note", relative_size="size_class",
    firing="preservation",
)
EARLIER = dict(
    historical_date="date", historical_heading_date="date", historical_index_date="date",
    historical_date_attribution="date", historical_subject="subject", historical_seal="seal_information",
    historical_provenience="provenience", historical_acquisition="acquisition",
    historical_collection="previous_collection", former_collection="previous_collection",
    historical_colour="colour", local_condition="preservation", impression_note="seal_information",
    historical_observation="object_note", historical_dating="date_note", historical_origin="provenience",
    material_as_published="material", reported_location="location",
    historical_museum_no="museum_no", historical_department="department",
)
TITLE_KEYS = {"american_met": "title", "carmentis": "title", "europe_mnw": "title",
              "american_congress": "catalogue_title", "nypl": "item_title", "inscriptifact": "title"}
DATE_SOURCES = {"bdtns", "carmentis", "relations_veldhuis", "american_kalamazoo", "american_reid"}
SOURCE_DATES = {"american_notizia", "american_kelsey", "american_saporetti", "yale_seals"}


def _holdings(source, d):
    """Keep institutional histories and group statements separate from item facts."""
    provider = source.provider
    if provider in ("leiden", "american_collections") and d.get("repository"):
        since = "since " + d["since"] if d.get("since") else ""
        source.add("collection_context", _join(d["repository"], since), scope="collection")
    elif provider in ("istanbul", "pushkin_history"):
        # The Istanbul note continues with a collection count and conservation
        # history, neither of which describes the individual tablet.
        statement = d.get("history", "")
        if provider == "istanbul":
            statement = statement.partition(" They describe ")[0]
        source.add("collection_context", statement, scope="collection")
    elif provider == "europe_groningen" and d.get("previous_institution"):
        source.add("previous_collection", d["previous_institution"])
        source.add("museum_no", d.get("previous_inventory"))
        source.add("acquisition", _join("Berlin", d.get("berlin_acquisition")))
        source.add("acquisition", _join(d.get("berlin_transfer"), d.get("berlin_exchange")))
    elif provider == "europe_weidner" and d.get("collection_history"):
        group = d["collection_history"]
        source.add("acquisition_context", group.get("detail"), scope=group["scope"], historical=True)
    elif provider == "paris_collections":
        history = d.get("collection_history")
        if isinstance(history, dict) and history.get("event"):
            source.add("acquisition_context", _join(history.get("prior_collection"), history["event"],
                       history.get("year")), scope="collection", historical=True)
        elif isinstance(history, str):
            source.add("collection_context", history, scope="collection", historical=True)
    elif provider == "europe_yoshida":
        for year in ("1988", "2008"):
            scope = year + " survey" if source.scope == "collection" else year
            source.add("collection", d.get("reported_collection_" + year), scope=scope, historical=True)
        if alternative := d.get("disputed_collection"):
            source.add("collection", alternative["reported"], scope="2008 survey", historical=True,
                       status=alternative["status"])


def _details(source, obj, d, row, issues):
    provider = source.provider
    if provider in ("cdli", "history") and (comment := d.get("cdli_comments")):
        # A few API fields repeat their full contents without a separator.
        # Keep bare database routing marks in evidence, not as prose.
        if copy := re.fullmatch(r"(.+)\1", comment):
            comment = copy[1]
        if not re.fullmatch(r"P\d{6,}(?: lead)?", comment):
            source.add("catalogue_note", comment)
    if provider == "measurement_audit":
        source.add("object_note", d.get("review"))
    source.transfer(d, DETAILS)
    source.transfer(d, EARLIER, historical=True)
    _holdings(source, d)
    if provider in TITLE_KEYS:
        source.add("catalogue_title", d.get(TITLE_KEYS[provider]))
    if "date_as_published" in d:
        source.add("date", d["date_as_published"],
                   status=_status(d.get("dating_status", d.get("date_as_published_status"))))
    if "seal_owner" in d:
        source.add("seal_owner", d["seal_owner"],
                   status=_status(d.get("attribution_status", d.get("seal_owner_status"))))
    if height := d.get("impression_height_mm"):
        source.add("impression_dimensions", "Height " + height + " mm")
    if size := d.get("seal_legend_dimensions"):
        source.add("impression_dimensions", "Legend " + size)
    if conservation := d.get("conservation"):
        if isinstance(conservation, dict):
            conservation = _join(conservation.get("treatment"), conservation.get("date"))
        source.add("preservation", conservation, scope="collection" if provider == "europe_groningen" else None)
    if isinstance(d.get("ruling"), str):
        source.add("object_note", d["ruling"], scope="group" if provider == "american_arnold" else None)
    elif isinstance(d.get("ruling"), dict):
        for part, ruling in d["ruling"].items():
            source.part(_join(source.component, part)).add("object_note", ruling)
    if "historical_month" in d:
        source.add("date_note", "Month " + d["historical_month"] if provider == "american_jaos"
                   else d["historical_month"], historical=True)
    if impression := d.get("seal_impression"):
        source.add("seal_information", _join("Seal impression", impression))
    if provider in DATE_SOURCES:
        source.add("date", d.get("date"))
    if provider in SOURCE_DATES:
        source.add("date", d.get("source_date"))
    if provider not in ("relations_groups", "edition_nsgu"):
        source.add("subject", d.get("subject"))
    if provider not in ("cdli", "cdli_previous"):
        source.add("dates_referenced", d.get("dates_referenced"))
    if "edition_date" in d:
        status = d.get("date_status")
        source.add("date", d["edition_date"], status="candidate" if status else "asserted")
        if status and status not in CONFIDENCE:
            source.add("date_note", status)
    if d.get("seal_recorded") or d.get("seal_reported"):
        source.add("seal_information", "Seal reported")
    if isinstance(d.get("seal"), str):
        source.add("seal_code" if provider == "bdtns" else "seal_information", d["seal"])

    if provider in ("cdli", "cdli_previous"):
        _cdli(source, row, d, issues)
    elif provider == "louvre":
        _louvre(source, obj, d)
    elif provider == "bdtns_remarks":
        for issue in row.get("issues", ()):
            if issue["kind"] == "remark_genre_conflict":
                source.add("genre", issue.get("photo_reading"), scope="BDTNS photo reading")
    elif provider == "mkgh":
        # The second line of Herstellung, when present, is a production place.
        date, _, place = d.get("production", "").partition("\n")
        source.add("date", date.rstrip(" ,"))
        source.add("production_place", place)
        source.add("artifact_type", d.get("component"))
    elif provider == "glyptic_material" and d.get("samples"):
        for item in d["samples"]:
            part = source.part(_join(item["sample"], item["component"], sep=" "))
            part.add("material_analysis", _join(d["method"], d["measured_quantity"],
                                               item["sum_clay_wt_percent"] + "%"))
    elif provider in ("glyptic", "glyptic_envelopes"):
        source.transfer(d, {"classification": "seal_information", "owner_as_reported": "seal_owner"})
        if scene := d.get("scene"):
            source.add("seal_information", _join(scene, *d.get("motifs", ())))
        if "bore_diameters_mm" in d:
            diameters = [" × ".join(map(str, pair)) + " mm" for pair in d["bore_diameters_mm"]]
            source.add("dimensions", _join("Bore diameters", *diameters, d.get("drilling")))
        if "legend_title" in d:
            source.add("seal_information", _join("Legend title " + d["legend_title"],
                                                 "tablet title " + d["tablet_title"]))
        for field in ("period", "date"):
            source.add(field, d.get(field + "_proposal"), status="candidate")
    elif provider in ("glyptic_marks", "glyptic_legal"):
        source.add("subject", d.get("topic"))
    elif provider == "sketchfab" and d.get("institutional_reference", "").startswith("https://viewer.cbl.ie/"):
        source.add("museum_record", d["institutional_reference"])
        source.add("authority_association", d.get("reign"))
    if provider in ("bm", "british_review"):
        # A description can name the enclosed tablet even when there is
        # no unique P for it. Keep the report on the numbered case itself.
        for ref in d.get("inventory_references", ()):
            if (ref.get("field") == "PX_physical_description" and ref.get("kind") == "case_of"
                    and (mark := obj.get("museum_no")) and (target := ref.get("museum_no"))):
                part = source.part(mark)
                part.add("artifact_type", "tablet case")
                # The museum can cite a different stem (25102,a and 25108).
                # Preserve that reading without endorsing the pairing.
                same = re.fullmatch(re.escape(target) + r",?[a-z]", mark, re.I)
                part.add("object_note", "Case of " + target, status="asserted" if same else "candidate")
        if d.get("case_link") and any(
                edge["kind"] == "case_of" and edge.get("origin_bm") == obj.get("museum_no")
                and edge.get("status") == "asserted" for edge in row.get("relations", ())):
            source.add("artifact_type", "tablet case")
        for uri in d.get("inscription_script_uris", ()):
            if uri.endswith("/cuneiform"):
                source.add("script", "cuneiform")
        if d.get("physical_description_facts", {}).get("seal_label_present"):
            source.add("seal_information", "Seal label present")
        if "bm_forgery" in issues or "bm_possible_forgery" in issues:
            source.add("authenticity", "Possible forgery" if "bm_possible_forgery" in issues else "Forgery")
    if provider == "british":
        facts = d.get("printed_facts", {})
        source.transfer(facts, dict(case_state="preservation", catalogue_label="genre"))
        if facts.get("seal_mentioned"):
            source.add("seal_information", "Seal mentioned")
    elif provider == "british_review" and (alt := d.get("alternative_inventory")):
        sub = replace(source, status=weaker(source.status, alt["status"]))
        if not obj:
            sub = sub.part(alt["museum_no"], scope="alternative")
        _physical(sub, alt, {}, issues)
        sub.add("object_note", alt.get("case_evidence"))
    elif provider == "american_isac":
        _isac(source, d)
    elif provider in ("american_haverford", "american_columbia", "american_hss4"):
        _register(source, d)
    elif provider == "american_arnold" and d.get("case_tablet_dimensions"):
        _measure(source.part("case-tablet"), d["case_tablet_dimensions"])
    elif provider == "american_harvard_lot" and not d.get("source_names_this_item"):
        source.add("acquisition_context", _join("Lot " + d["lot"], d["year"],
                                               "reported vendor " + d["reported_vendor"]), scope="lot")
    elif provider == "american_hoffman":
        history = d.get("collection_history", {})
        collection = replace(source, scope="collection", component=None)
        collection.add("previous_collection", history.get("historical_repository"))
        collection.add("acquisition_context", history.get("purchases"))
        group = d.get("historical_group")
        if d.get("date_table"):
            source.add("authority_association", group, scope="group")
        elif group == "palaeographic assignment":
            source.add("date_note", group, scope="group")
        source.add("seal_information", d.get("seal", {}).get("name_as_read"))
        for month in d.get("month_table", ()):
            source.add("date_note", month.get("name"))
    elif provider == "american_oracc":
        for item in d.get("concordances", ()):
            sub = source.part(item["museum_no"]) if source.scope == "component" else source
            sub.transfer(item, dict(date_of_origin="date", museum_no="museum_no", period="period",
                                    provenience="provenience", object_type="artifact_type"))
    elif provider == "istanbul_itt":
        _itt(source, d)
    elif provider == "istanbul_editions":
        for entry in d["editions"]:
            history = entry.get("edition_history", {})
            if years := history.get("campaign_years_in_title"):
                source.add("excavation_context", _join(entry["designation"], history.get("excavator"),
                           "campaigns " + " and ".join(years)), status=entry["status"], scope="edition")
    elif provider == "istanbul_studies":
        for item in d["studies"]:
            source.add("date", item.get("date_in_study"), status=item["status"])
            source.add("preservation", item.get("preservation_report"), status=item["status"])
    elif provider == "istanbul_suter":
        if label := d.get("study_assignment"):
            source.add("seal_information", "Suter " + label, status=_status(d.get("attribution_status")))
        if d.get("scope") == "seal_study":
            source.add("seal_information", d.get("name_in_study"), status=_status(d.get("attribution_status")))
    elif provider == "yale":
        # A photograph can be identified by the visible ink and layout
        # even when the museum record hosting it is for a different object.
        status = "candidate" if "caption_conflict" in issues else "asserted"
        source.add("other_inventory", d.get("catalog_number"), status=status)
    elif provider in ("yale_delaporte", "glyptic_loans") and d.get("carrier"):
        source.add("seal_information", "Carrier " + d["carrier"])
    elif provider == "yale_parrot" and d.get("role") == "excavated seal":
        source.add("excavation_no", d.get("field_no"))
    elif provider == "yale_parrot_history":
        source.add("description", d.get("description"), historical=True)
    elif provider == "specialist_armep":
        source.transfer(d.get("manuscript", {}), dict(language="language", object_type="artifact_type",
                        genre="genre", period="period", ruler="authority_association"))
    elif provider == "specialist_adab":
        source.add("provenience", d.get("historical_assignment"), historical=True)
    elif provider == "girsu":
        source.transfer(d.get("catalogue", {}), dict(catalogue_genre="genre",
                        provenience_raw="provenience", museum_number="museum_no"), historical=True)
    elif provider in ("relations_ast_cdli", "relations_ast_bdtns"):
        for entry in d.get("entries", ()):
            for field in ("date", "provenience"):
                source.add(field, entry.get(field), status=entry["status"])
    elif provider in ("relations_chronology", "relations_routes", "relations_expenses",
                      "relations_dossiers", "relations_accounts", "relations_such"):
        parts = d.get("components", ()) if provider == "relations_such" else ()
        for entry in parts:
            source.part(entry["component"]).add("date", entry["date"])
        for entry in d.get("occurrences", d.get("citations", ())):
            if history := entry.get("collection_history"):
                field = "excavation_context" if history["kind"] == "excavation_campaign" else "acquisition_context"
                source.add(field, _join(history["inventory_group"], history["year_as_printed"]),
                           status=history["status"], scope=history["scope"])
            if group := entry.get("chronological_group"):
                source.add("date_note", group, scope="chronological group")
            role = entry.get("date_role", "date")
            if role in ("date", "replacement_date"):
                if any(entry.get("date") == part["date"] for part in parts):
                    continue
                sub = source.part(entry["component"], scope="edition component") if entry.get("component") else source
                sub.add("date", entry.get("date"), status=_status(entry.get("status")))
            elif role == "withdrawn_date":
                source.add("date_note", "Withdrawn date " + entry["date"], status="candidate")
    elif provider == "europe_reid":
        source.add("date", d.get("date"))
    elif provider == "europe_cripps":
        for entry in d.get("observations", ()):
            source.add("date", entry.get("date_as_printed"), status=_status(entry.get("status")))
    elif provider == "europe_judge":
        source.add("date", d.get("author_chronology"), status=_status(d.get("date_status")))
    elif provider == "paris_tello" and (place := d.get("find_context")):
        source.add("excavation", _join(place.get("place"), place.get("location"),
                   place.get("year"), place.get("limit")), status=_status(place.get("status")))
    elif provider == "paris_notizia":
        for entry in d["date_observations"]:
            source.add("date", entry["notation"], status=_status(entry.get("status")))
    elif provider == "paris_publications":
        source.add("acquisition_context", d.get("group_acquisition"), scope="group")
        source.add("date_note", d.get("group_date"), scope="group")
    elif provider == "paris_years":
        for entry in d["year_name_observations"]:
            source.add("year_name", entry["label"], status=_status(entry.get("status")))
    elif provider == "edition_sales":
        source.add("acquisition_context", d.get("provenance"), scope="lot")
    elif provider == "edition_nsgu":
        source.add("subject", d.get("subject", {}).get("topic"))
    elif provider == "edition_sumerisch":
        for item in d.get("parts", ()):
            part = source.part(item["part"])
            part.transfer(item, dict(inventory="museum_no", collection="collection"))
            if item.get("sealed"):
                part.add("seal_information", "sealed")
    elif provider == "american_collections":
        source.add("acquisition_context", d.get("acquisition_history"), scope="collection")
        if "preliminary_date" in issues:
            source.add("date_note", _join(d.get("date_as_catalogued"), "preliminary CDLI dating"),
                       status="candidate")
    elif provider == "strasbourg":
        source.add("acquisition_context", d.get("acquisition"), scope="collection")
    elif provider == "literature_pages":
        source.add("subject", d.get("description"))
        for part, date in d.get("historical_dates", {}).items():
            source.part(part).add("date", date)
    elif provider == "relations":
        _notes(source, d)


def _component_scope(source, obj, d, issues):
    """Use only the component labels supplied by the catalogue or register."""
    provider = source.provider
    mark = obj.get("museum_no")
    if provider == "british_review" and source.scope == "alternative" and mark:
        return source.part("BM " + mark, scope="alternative")
    if provider in ("bdtns", "oracc") and "and other casts" in (mark or "").lower():
        return source.part(mark, scope="cast group")
    if provider == "mkgh" and d.get("component") and re.search(r"\.[ab]$", mark or ""):
        return source.part(_join(mark, d["component"], sep=" "))
    if provider == "american_collections" and d.get("described_part") == "envelope":
        labels = {item["locator"] for item in source.row.get("resources", ()) if item.get("locator")}
        return source.part(_join(next(iter(labels)) if len(labels) == 1 else None, "envelope", sep=" "))
    if provider == "yale_delaporte" and d.get("role") == "seal record":
        return source.part(d.get("entry_inventory"), scope="seal_carrier")
    if provider == "yale_delaporte" and d.get("component"):
        return source.part(d["component"], scope=source.scope)
    if provider == "glyptic_material" and d.get("samples"):
        return replace(source, component=" / ".join(x["sample"] for x in d["samples"]))
    if source.scope != "component" and "component_scope" not in issues:
        return source
    if provider in ("american_hss4", "american_columbia"):
        # A combined entry names an institution and then lists separate
        # physical components. The register supplies each component label.
        return replace(source, scope="combined entry")
    if provider == "american_haverford" and len(d.get("register", ())) == 1:
        mark = "HLC " + d["register"][0]["number"]
    elif provider == "american_hoffman":
        mark = d.get("cdli_mark")
    elif provider == "american_arnold" and d.get("case_tablet_dimensions"):
        mark = "case-tablet"
    elif provider == "edition_nsgu":
        mark = d.get("cdli_anchor", {}).get("museum_no")
    elif provider == "istanbul_suter":
        mark = d.get("cited_inventory")
    return source.part(mark or source.component)


def _unopened_case(row, identifiers):
    """The same outside measurement can be listed under both eBL keys."""
    data = row.get("details", {})
    objects = data.get("objects", {})
    if len(objects) != 2 or not all(o.get("object_type") == "tablet in unopened case"
                                    and o.get("dimensions") for o in objects.values()):
        return
    a, b = objects.values()
    if a["dimensions"] != b["dimensions"]:
        return
    accepted = {i["value"] for i in identifiers if i["scheme"] == "ebl"
                and i["status"] in ("asserted", "confirmed")}
    if accepted != objects.keys():
        return
    registrations = {i["ebl_number"]: i["value"] for i in row.get("identifiers", ())
                     if i["scheme"] == "bm" and i.get("ebl_number") in objects}
    if registrations.keys() != objects.keys() or len(set(registrations.values())) != 1:
        return
    for key in objects:
        members = {m["number"]: m.get("envelope") for g in data.get(key, {}).get("join_groups", ())
                   for m in g if m.get("checked") is True}
        if members.keys() != objects.keys() or set(members.values()) != {False, True}:
            return
        if checked_envelope(key, data[key]) != members[key]:
            return
    if sum(checked_envelope(k, data[k]) for k in objects) == 1:
        return a["dimensions"]


def _ebl_object(source, key, obj, fragment, issues, superseded):
    """A join member's role belongs to its own number, never to its suffix."""
    accession = obj.get("accession_no")
    if source.scope == "record" and (source.eid, "component_accession", accession) in source.aliases:
        # A separately checked registration may designate a case even
        # though the eBL inventory and the museum URL name its tablet.
        source.part(accession).add("accession_no", accession)
        obj = {name: value for name, value in obj.items() if name != "accession_no"}
    members = [member for group in fragment.get("join_groups", ()) for member in group]
    if checked_envelope(key, fragment):
        source = source.part(key)
        source.add("artifact_type", "envelope (eBL join group)")
        # A single record can name the counterpart as its accession. In
        # that case neither the accession nor the size identifies the case.
        accession = obj.get("accession_no")
        if accession and accession != key and any(
                member.get("number") == accession and member.get("checked") is True
                and member.get("envelope") is False for member in members):
            source.part(accession).add("accession_no", accession)
            if obj.get("dimensions"):
                unassigned = source.part(_join(key, accession, "measured part uncertain"))
                _measure(unassigned, obj["dimensions"], "candidate")
            obj = {k: v for k, v in obj.items() if k not in ("accession_no", "dimensions")}
    # Earlier search receipts kept isolated keywords. A direct description
    # can instead say "tag for tablet basket" or qualify a condition.
    kind = obj.get("object_type", "")
    if source.provider == "ebl" and source.status in ("confirmed", "asserted"):
        if (kind and kind != "tablet") or checked_envelope(key, fragment):
            superseded.add((key, "tablet"))
        superseded.update((key, term) for term in fragment.get("superseded_search_conditions", ()))
        if kind == "tablet" and checked_envelope(key, fragment):
            obj = dict(obj, object_type_status="candidate")
    # A disputed registration alone is insufficient. The inventory review
    # identifies descriptions matched to a separate object. Limit this to
    # their derived observations, leaving joins and catalogue keys intact.
    if (source.provider, "description_key", key) in source.cautions:
        fields = ("artifact_type", "material", "preservation", "object_note", "date_note")
        source = replace(source, cautions=source.cautions | {(source.provider, f, None) for f in fields})
    if source.provider == "ebl_search":
        if kind == "tablet" and (key, kind) in superseded:
            obj = {k: v for k, v in obj.items() if k != "object_type"}
        if terms := obj.get("preservation"):
            if "written off" in terms:
                source.add("object_note", "written off")
            obj = dict(obj, preservation=[term for term in terms if not isinstance(term, str)
                                          or (term != "written off" and (key, term) not in superseded)])
    _physical(source, obj, fragment, issues)
    _ebl(source, fragment, key, superseded)


def _read(source, identifiers, superseded):
    row = source.row
    issues = {issue["kind"] for issue in row.get("issues", ())}
    obj = row.get("object", {})
    details = row.get("details", {})
    source = _component_scope(source, obj, details, issues)
    if source.provider == "american_isac" and details.get("components"):
        for member in details["components"]:
            part = source.part(member.get("object", {}).get("museum_no"), member["status"])
            _read(replace(part, row=member), [i for i in identifiers if i.get("url") == member.get("url")],
                  superseded)
        return
    if source.provider in ("ebl", "ebl_search"):
        outside = source.provider == "ebl" and _unopened_case(row, identifiers)
        if outside:
            _measure(replace(source, scope="tablet in unopened case", component=None), outside)
        for item in identifiers:
            if item["scheme"] != "ebl":
                continue
            key = item["value"]
            observation = details.get("objects", {}).get(key, obj)
            if not observation:
                continue
            if outside:
                observation = {k:v for k,v in observation.items() if k != "dimensions"}
            sub = replace(source, status=weaker(source.status, item["status"]))
            if source.scope == "component" or item["scope"] == "component":
                sub = sub.part(key)
            elif "objects" in details or source.aliases.get(
                    (source.eid, "museum_no", key)) in ("candidate", "unresolved"):
                # Several eBL keys may be alternatives. A catalogue can
                # also dispute a mark while maintaining its direct link.
                sub = replace(sub, scope="eBL " + key)
            fragment = details.get(key, details)
            _ebl_object(sub, key, observation, fragment, issues, superseded)
        return
    for item in identifiers:
        url = item.get("url")
        if item["scheme"] not in MUSEUMS or not url or item.get("url_basis") == "scheme_route":
            continue
        if url.startswith("https://manifests.collections.yale.edu/"):
            url = details.get("manifest_homepage")
        scope = item["scope"] if item["scope"] != "record" else source.scope
        # The 2014 BM RDF is historical. A modern registration URL is a
        # separate observation whose effective status is assigned at lookup.
        link = replace(source, historical=False) if source.provider == "bm" else source
        link.add("museum_record", url, status=item["status"], scope=scope)
    if obj:
        _physical(source, obj, details, issues)
    _details(source, obj, details, row, issues)


# Field-specific cautions from other observations in the same dossier.
CROSS_CHECKS = {
    ("glyptic_flags", "seal_code_n_with_other_evidence"): ("bdtns", "seal_code", "N"),
    ("glyptic_flags", "unsealed_with_other_evidence"): ("cdli", "seal_information", "unsealed"),
    ("paris_excavations", "louvre_dimension_outlier"): ("louvre", "dimensions", None),
    ("europe_yoshida", "collection_review"): (
        "cdli", "collection", "National Postal Museum, Ottawa, Ontario, Canada"),
}


def _remark_cautions(issue):
    """Only weaken readings specifically challenged by a structured remark.

    The remark is evidence for the review, separate from the sources whose
    assertions it challenges. Match the same literal across historical and
    current sources to avoid presenting repetitions as uncontested readings.
    """
    kind = issue["kind"]
    if kind == "remark_rejected_description":
        if issue.get("rejected_date") == "AS02.01":
            for field in ("date", "dates_referenced"):
                yield None, field, "as02 - 01 - 00"
                yield None, field, "amar-suen.02.01.00"
        if issue.get("rejected_genre") == "messenger text":
            yield None, "genre", "messenger text"
            yield None, "subgenre", "messenger text"
            yield "cdli", "genre_note", None
            yield "history", "genre_note", None
    elif kind == "remark_genre_conflict" and issue.get("as_catalogued") == "four-column Sumerian incantation":
        for value in ("prayer", "literary", "prayer/incantation", "canonical / magic"):
            yield None, "genre", value
        yield "cdli", "genre_note", None
        yield "history", "genre_note", None
    elif kind == "remark_provenience_conflict" and issue.get("rejected") == "6Girsu":
        for value in ("girsu (mod. tello)", "girsu", "ĝirsu"):
            yield None, "provenience", value


def _named_object(source, objects, parts):
    """Keep attributes on the named alternative or constituent in a dossier."""
    row = source.row
    mark = row.get("object", {}).get("museum_no", "")
    if source.provider in ("bdtns", "oracc") and mark:
        for i in row.get("identifiers", ()):
            if i["scheme"] != "bdtns":
                continue
            code = i["value"]
            if code in objects and normalize(mark) == normalize(objects[code]["inventory"]):
                return source.part(f"BDTNS {code} · {mark}", objects[code]["status"], "inventory attribution")
            # The catalogue identifies a part. The associated text can be
            # a composite edition, so do not narrow the whole edition.
            if source.provider == "oracc" and code in parts:
                terms = re.split(r"\s*[+&]\s*", parts[code])
                if normalize(mark) in {normalize(v) for v in terms}:
                    return source.part(mark)
    if source.provider in ("bm", "british_review", "ebl") and mark:
        for item in objects.values():
            if (item.get("accession") and item["accession"] == row["object"].get("accession_no")
                    and normalize(item["inventory"]) in (normalize(mark), normalize("BM " + mark))):
                return source.part(item["inventory"], item["status"], "inventory attribution")
    return source


def sections(record):
    """Project a Catalogue dossier into ordered object and document claims."""
    fields = defaultdict(lambda: defaultdict(set))
    aliases = {}
    for row in record.get("aliases", ()):
        field = "museum_no" if row["field"] == "museum_number" else row["field"]
        if field in INVENTORIES:
            key = row["evidence_id"], field, row["value"]
            aliases[key] = weaker(aliases.get(key, "confirmed"), row["status"])
            if field == "accession_no" and row.get("scope") == "component":
                aliases[row["evidence_id"], "component_accession", row["value"]] = row["status"]
    redirected = set()
    cautions = set()
    objects, parts = {}, {}
    crossed = {}
    factgrid_place = set()
    uncertain_cdli_place = False
    for evidence in record["evidence"]:
        provider = evidence["source"]
        row = evidence["data"]
        if provider == "cdli" and row.get("object", {}).get("is_provenience_uncertain"):
            uncertain_cdli_place = True
        if (provider == "factgrid" and evidence["status"] in ("asserted", "confirmed")
                and row.get("details", {}).get("entity_ids", {}).get("P695") == ["Q389832"]):
            factgrid_place.add(evidence["id"])
        if provider == "reviewed" and (values := row.get("details", {}).get("disputed_case_date")):
            cautions.update((name, field, value) for name in ("cdli", "history", "oracc", "bdtns", "ebl_search")
                            for field in ("date", "dates_referenced") for value in values)
        if provider == "concordance":
            parts.update((i["value"], i["inventory"])
                         for i in row.get("details", {}).get("component_identifiers", ())
                         if i["scheme"] == "bdtns" and i.get("inventory"))
        if provider == "reviewed" and (q := row.get("details", {}).get("qualifications", {}).get("object_text")):
            for name in q.get("sources", ("cdli", "history", "oracc", "relations_ast_bdtns", "relations_ast_cdli")):
                cautions.update([(name, "date", None), (name, "dates_referenced", None)])
                if q.get("conflicting_catalogue"):
                    cautions.add((name, "provenience", None))
        for issue in row.get("issues", ()):
            if provider == "inventory_review" and (key := issue.get("description_key")):
                cautions.add((issue["provider"], "description_key", key))
                if issue.get("description_date"):
                    cautions.add((issue["provider"], "description_date", key))
            if provider == "reviewed" and issue["kind"] == "crossed_messenger_metadata":
                crossed[issue["bdtns"]] = issue
            if provider == "bdtns_remarks" and evidence["status"] in ("confirmed", "asserted"):
                cautions.update(_remark_cautions(issue))
            if provider == "american_isac" and issue["kind"] == "redirect" and row.get("url"):
                redirected.add(row["url"])
            if check := CROSS_CHECKS.get((provider, issue["kind"])):
                cautions.add(check)
            if provider == "concordance" and issue["kind"] == "edition_date_disagreement":
                cautions.add((issue["provider"], "date", issue["value"]))
            if provider == "concordance" and issue["kind"] == "competing_objects":
                objects.update((i["bdtns"], i) for i in issue["objects"])
            if provider == "bm" and issue["kind"] == "bm_accession_inventory_conflict":
                # The unsuffixed inventory may describe a different object.
                for name in ("cdli", "oracc", "history"):
                    cautions.add((name, "artifact_type", None))
            if provider == "europe_yoshida" and issue["kind"] == "collection_review":
                cautions.add(("history", "collection", "private: Yoshida, Hiroshima, Japan"))
    identifiers = defaultdict(list)
    for item in record.get("identifiers", ()):
        if item.get("url") in redirected:
            continue
        identifiers[item["evidence_id"]].append(item)

    def order(row):
        return PRIORITY.index(row["source"]) if row["source"] in PRIORITY else len(PRIORITY)

    superseded = set()  # PRIORITY visits direct eBL descriptions before search summaries.
    measurements = _measurement_reviews(record["evidence"])
    for evidence in sorted(record["evidence"], key=order):
        row = evidence["data"]
        eid = evidence["id"]
        provider = evidence["source"]
        scope = evidence.get("scope") or scope_of(row)
        source = _Source(fields, aliases, cautions, eid, provider, evidence["status"], scope,
                         scope == "historical" or provider in HISTORICAL, row, measurements=measurements)
        if objects or parts:
            source = _named_object(source, objects, parts)
        if provider == "bdtns" and crossed:
            for item in identifiers[eid]:
                if item["scheme"] == "bdtns" and (issue := crossed.get(item["value"])):
                    source = replace(source, cautions=cautions | {
                        (provider, "date", issue["date"]),
                        (provider, "dimensions", issue["dimensions"] + " (unit unstated)")})
        _read(source, identifiers[eid], superseded)

    result = {section: {name: list(_claims(name, fields[name])) for name in order if name in fields}
              for section, order in (("object", OBJECT), ("document", DOCUMENT))}
    # FactGrid P695 is a positive catalogue statement even on records
    # for which the current CDLI record qualifies the same attribution.
    if uncertain_cdli_place and factgrid_place:
        for claim in result["object"].get("provenience", ()):
            if factgrid_place.intersection(claim["evidence"]):
                claim["qualification"] = "The FactGrid place label alone cannot resolve CDLI’s uncertainty."
    return result
