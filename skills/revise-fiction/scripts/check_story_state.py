#!/usr/bin/env python3
"""Check NE-1.1 ledger structure and links; never judge manuscript meaning."""
from pathlib import Path
import argparse
import importlib.util
import json
import sys

SKILL_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = SKILL_ROOT / "references/NE-1.0/EXECUTION/contract.py"
_spec = importlib.util.spec_from_file_location("ne10_contract", CONTRACT_PATH)
_contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_contract)
SCHEMA = json.loads((SKILL_ROOT / "references/NE-1.1/state.schema.json").read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def index(items, label):
    result = {}
    for item in items:
        require(item["id"] not in result, f"{label}: duplicate id {item['id']}")
        result[item["id"]] = item
    return result


def validate_ledger(data):
    _contract.check_schema_definition(SCHEMA)
    _contract.validate(data, SCHEMA)
    parent, branch = data["parent_branch_id"], data["branch_id"]
    fork = data["fork_scene_id"]
    sources = index(data["sources"], "sources")
    chars = index(data["characters"], "characters")
    scenes = index(data["scenes"], "scenes")
    states = index(data["states"], "states")
    index(data["threads"], "threads")
    require("WORLD" not in chars, "characters: WORLD is reserved")
    require(len({s["order"] for s in scenes.values()}) == len(scenes), "scenes: duplicate chronological order")
    if parent is None:
        require(fork is None, "main branch: fork_scene_id requires a parent")
    else:
        require(parent != branch, "branch cannot be its own parent")
        require(fork in scenes, "branch: fork scene must be included")
        require(bool(data["allowed_changes"]), "branch: allowed changes are required")
    for source in sources.values():
        require(source["work_id"] == data["work_id"], f"{source['id']}: different work")
        require(source["branch_id"] in {branch, parent}, f"{source['id']}: unrelated branch")

    def position(record, with_phase=False):
        require(record["scene_id"] in scenes, f"{record['id']}: unknown scene")
        order = scenes[record["scene_id"]]["order"]
        if parent is not None:
            require(order >= scenes[fork]["order"], f"{record['id']}: precedes the branch snapshot")
        return (order, {"ENTRY": 0, "EXIT": 1}[record["phase"]]) if with_phase else order

    def check_evidence(record, inherited=False):
        refs = []
        for eid in record["evidence_ids"]:
            require(eid in sources, f"{record['id']}: unknown evidence {eid}")
            refs.append(sources[eid])
        parent_refs = [s for s in refs if s["branch_id"] == parent]
        if inherited:
            require(parent is not None and record["scene_id"] == fork and record["previous_id"] is None,
                    f"{record['id']}: invalid inherited snapshot")
            require(bool(parent_refs), f"{record['id']}: inherited snapshot lacks parent evidence")
        else:
            require(not parent_refs, f"{record['id']}: parent evidence outside inherited snapshot")
        if record["adoption"] == "ACCEPTED" and any(s["kind"] == "CANDIDATE" for s in refs):
            require(any(s["kind"] == "USER_SETTING" and s["branch_id"] == branch for s in refs),
                    f"{record['id']}: candidate promoted without current-branch acceptance evidence")
        return refs

    for record in states.values():
        position(record, True)
        if record["dimension"] == "WORLD":
            require(record["subject"] == "WORLD" and record["target"] is None, f"{record['id']}: WORLD subject/target mismatch")
        else:
            require(record["subject"] in chars, f"{record['id']}: unknown character")
        if record["target"] is not None:
            require(record["target"] in chars, f"{record['id']}: unknown target")
        if record["dimension"] == "RELATIONSHIP":
            require(record["target"] is not None and record["target"] != record["subject"],
                    f"{record['id']}: relationship needs a different target")
        if record["certainty"] == "UNKNOWN":
            require(record["value"] is None, f"{record['id']}: UNKNOWN must have null value")
        else:
            require(record["value"] is not None and bool(record["evidence_ids"]), f"{record['id']}: stated value needs evidence")
        check_evidence(record, record["inherited"])

    latest = {}
    for record in sorted(states.values(), key=lambda r: position(r, True)):
        key = (record["subject"], record["target"], record["dimension"], record["aspect"])
        previous = latest.get(key)
        expected = previous["id"] if previous else None
        require(record["previous_id"] == expected, f"{record['id']}: expected previous_id {expected!r}")
        if previous:
            require(position(previous, True) < position(record, True), f"{record['id']}: duplicate state at one point")
            changed = (previous["value"], previous["certainty"]) != (record["value"], record["certainty"])
            require(not changed or bool(record["change_cause"]), f"{record['id']}: changed state lacks cause")
        latest[key] = record

    last_thread = {}
    for record in sorted(data["threads"], key=position):
        position(record)
        require(bool(record["evidence_ids"]), f"{record['id']}: thread needs evidence")
        parent_evidence = any(sources.get(eid, {}).get("branch_id") == parent for eid in record["evidence_ids"]) if parent else False
        check_evidence(record, parent_evidence)
        previous = last_thread.get(record["thread_id"])
        expected = previous["id"] if previous else None
        require(record["previous_id"] == expected, f"{record['id']}: expected previous thread {expected!r}")
        if previous:
            require(position(previous) < position(record), f"{record['id']}: consolidate same-scene thread changes")
        last_thread[record["thread_id"]] = record
    return {"sources": len(sources), "scenes": len(scenes), "states": len(states), "threads": len(data["threads"])}


def reject_constant(value):
    raise ValueError(f"invalid JSON number {value}")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key {key}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--fixture", action="store_true", help="Mark synthetic validation input.")
    args = parser.parse_args()
    try:
        data = json.loads(args.ledger.read_text(encoding="utf-8"), parse_constant=reject_constant, object_pairs_hook=unique_object)
        counts = validate_ledger(data)
    except (OSError, ValueError) as exc:
        print(f"NE-1.1 STATE STRUCTURE FAIL: {exc}", file=sys.stderr)
        return 1
    label = "PASS" if counts["states"] or counts["threads"] else "EMPTY"
    kind = "TEST_FIXTURE" if args.fixture else "PROVIDED_LEDGER"
    print(f"NE-1.1 STATE STRUCTURE {label} | {kind} | " + json.dumps(counts, ensure_ascii=False))
    print("MANUSCRIPT_SEMANTIC_REVIEW: NOT_RUN")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
