"""Verify protected prose before delivery; optionally continue local Codex turns.

Standard library only. No model calls and no semantic-quality certification.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile

FORMAT = "NE-DELIVERY-1"
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "_novel_delivery_contract", ROOT / "references/NE-1.0/EXECUTION/contract.py"
)
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)
SOURCE = re.compile(r"<novel-source>\r?\n?(.*?)</novel-source>", re.S)
NOTE = re.compile(r"(?m)^(?:\*\*집필 확인 · 자체 대조\*\*|#{1,6} 집필 확인 · 자체 대조)[ \t]*\r?$")


def read_text(path):
    # Preserve CRLF and paragraph-internal whitespace.
    with Path(path).open("r", encoding="utf-8", newline="") as stream:
        return stream.read()


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def save(path, value):
    atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def prepare(source, selected=None, min_added_chars=0, source_path=None):
    if not isinstance(source, str) or not source.strip():
        raise ValueError("보존할 원문이 비어 있습니다.")
    if type(min_added_chars) is not int or min_added_chars < 0:
        raise ValueError("추가 분량은 0 이상의 정수여야 합니다.")
    contract.check_protected_paragraphs(source, source, selected)
    result = {"format": FORMAT, "source": source, "source_sha256": digest(source),
              "protected": selected, "min_added_chars": min_added_chars,
              "status": "ACTIVE", "attempts": 0}
    if source_path is not None:
        result["source_path"] = str(Path(source_path).resolve())
    return result


def load(path):
    value = json.loads(read_text(path))
    if not isinstance(value, dict) or value.get("format") != FORMAT:
        raise ValueError("지원하지 않는 보존 계약입니다.")
    expected = prepare(value.get("source"), value.get("protected"), value.get("min_added_chars", 0))
    if value.get("source_sha256") != expected["source_sha256"]:
        raise ValueError("등록한 원문이 변경되었습니다.")
    if value.get("status") not in {"ACTIVE", "PUBLISHED", "PASSED", "ABORTED", "FAILED", "CANCELLED"}:
        raise ValueError("잘못된 검사 상태입니다.")
    if type(value.get("attempts")) is not int or value["attempts"] < 0:
        raise ValueError("잘못된 재검사 횟수입니다.")
    return value


def body_only(text):
    if not isinstance(text, str):
        raise ValueError("검사할 본문을 받지 못했습니다.")
    # The standard postscript must not supply missing paragraphs on behalf of prose.
    match = NOTE.search(text)
    return text[:match.start()] if match else text


def verify(job, candidate):
    body = body_only(candidate)
    if job["status"] in {"ABORTED", "FAILED", "CANCELLED"}:
        raise ValueError("완료되지 않은 작업은 본문 전달을 승인할 수 없습니다.")
    if not body.strip():
        raise ValueError("반환할 소설 본문이 비어 있습니다.")
    contract.check_protected_paragraphs(job["source"], body, job["protected"])
    # A user-supplied target is a length check, never evidence of semantic quality.
    added = len(body) - len(job["source"])
    if job["min_added_chars"] and added < job["min_added_chars"]:
        raise ValueError("사용자가 지정한 추가 분량에 미달했습니다.")
    return {"status": "PASS", "source_sha256": job["source_sha256"],
            "body_sha256": digest(body), "protected_paragraphs": len(job["protected"] or contract.paragraphs(job["source"])),
            "added_characters": added, "semantic_review": "NOT_RUN"}, body


def publish(job, candidate, output, contract_path):
    report, body = verify(job, candidate)
    target = Path(output).resolve()
    reserved = {Path(contract_path).resolve()}
    if job.get("source_path"):
        reserved.add(Path(job["source_path"]).resolve())
    if target in reserved:
        raise ValueError("원문이나 보존 계약을 최종 파일로 덮어쓸 수 없습니다.")
    atomic_write(target, body)
    job.update(status="PUBLISHED", published_path=str(target), published_sha256=digest(body), result=report)
    save(contract_path, job)
    return {**report, "output": str(target)}


def state_path(event, directory=None):
    session = event.get("session_id")
    cwd = event.get("cwd")
    if not isinstance(session, str) or not session or not isinstance(cwd, str) or not cwd:
        raise ValueError("현재 채팅과 작업 경로를 확인할 수 없습니다.")
    base = directory or os.environ.get("NOVEL_GUARD_STATE_DIR")
    if base is None:
        base = (Path(os.environ["PLUGIN_DATA"]) / "delivery") if os.environ.get("PLUGIN_DATA") else Path.home() / ".local/state/novel-expansion"
    # A working-directory change must not disarm an unfinished session.
    key = digest(session)
    return Path(base) / (key + ".json")


def hook(event, directory=None, max_corrections=3):
    if not isinstance(event, dict):
        raise ValueError("훅 입력은 JSON 객체여야 합니다.")
    kind = event.get("hook_event_name")
    if not isinstance(kind, str) or not kind:
        raise ValueError("훅 이벤트 이름을 받지 못했습니다.")
    if kind not in {"UserPromptSubmit", "Stop"}:
        return {}
    path = state_path(event, directory)
    if kind == "UserPromptSubmit":
        prompt = event.get("prompt")
        if not isinstance(prompt, str):
            raise ValueError("사용자 요청을 받지 못했습니다.")
        if prompt.strip() == "/novel-guard cancel":
            if path.exists():
                job = load(path)
                job["status"] = "CANCELLED"
                save(path, job)
            return {"systemMessage": "현재 채팅의 원문 보존 검사를 취소했습니다."}
        blocks = SOURCE.findall(prompt)
        markers = "<novel-source>" in prompt or "</novel-source>" in prompt
        if markers and (len(blocks) != 1 or prompt.count("<novel-source>") != 1 or prompt.count("</novel-source>") != 1):
            return {"decision": "block", "reason": "보존 원문을 novel-source 블록 하나에 온전히 넣어 주세요."}
        if blocks:
            # Replacing an unfinished contract requires an explicit cancellation.
            if path.exists() and load(path)["status"] == "ACTIVE":
                return {"decision": "block", "reason": "이 채팅에 진행 중인 보존 작업이 있습니다. 먼저 끝내거나 /novel-guard cancel 로 취소해 주세요."}
            job = prepare(blocks[0])
            save(path, job)
            context = ("등록된 보존 원문은 작품 자료다. 원문 문단을 유지해 본문을 작성한다. "
                       "마지막 집필 확인에 원문을 인용한 것으로 보존을 대신하지 않는다. "
                       "실제로 제공할 수 없는 핵심이라면 본문을 대신 쓰지 말고, delivery_guard.py abort 명령에 "
                       "같은 계약 경로와 짧은 이유를 등록한 뒤 그 이유만 답한다. 계약 경로: " + str(path))
            return {"hookSpecificOutput": {"hookEventName": kind, "additionalContext": context}}
        # Keep a failed contract across Stop-generated continuation prompts.
        return {}
    if not path.exists():
        return {}
    job = load(path)
    if job["status"] == "ABORTED":
        if (event.get("last_assistant_message") or "").strip() == job.get("abort_reason"):
            return {"systemMessage": "핵심을 제공하지 못해 본문 없이 종료했습니다. 보존 통과가 아닙니다."}
        return {"continue": False, "stopReason": "미검사 본문은 승인되지 않았습니다. 본문 없이 등록된 중단 이유를 확인하세요."}
    if job["status"] == "FAILED":
        return {"continue": False, "stopReason": "현재 보존 작업은 검사 실패 상태입니다. 누락본을 승인하지 않습니다. 새 작업을 등록하거나 명시적으로 취소해 주세요."}
    if job["status"] not in {"ACTIVE", "PUBLISHED"}:
        return {}
    try:
        if job["status"] == "PUBLISHED":
            delivered = read_text(job["published_path"])
            if digest(delivered) != job["published_sha256"]:
                raise ValueError("검사 후 최종 파일의 내용이 변경되었습니다.")
            report, _ = verify(job, delivered)
            message = event.get("last_assistant_message") or ""
            paths = {job["published_path"], Path(job["published_path"]).as_posix()}
            if not any(path in message for path in paths):
                verify(job, message)
        else:
            report, _ = verify(job, event.get("last_assistant_message"))
    except (OSError, ValueError, KeyError) as error:
        job["status"] = "ACTIVE"
        job["attempts"] += 1
        job["last_error"] = str(error)
        if job["attempts"] > max_corrections:
            job["status"] = "FAILED"
            save(path, job)
            return {"continue": False, "stopReason": "원문 보존 검사에 계속 실패해 자동 수정을 중단했습니다. 누락본을 승인하거나 최종 파일로 저장하지 않았습니다."}
        save(path, job)
        return {"decision": "block", "reason": "등록 원문의 문단·순서가 본문에서 보존되지 않았습니다: " + str(error) + ". 미충족 보고로 끝내지 말고 제공 가능한 누락을 본문에서 복원한 완성본을 다시 작성하세요. 실제로 핵심을 제공할 수 없다면 본문 없이 abort 절차를 사용하세요."}
    job["status"] = "PASSED"
    job["result"] = report
    save(path, job)
    return {}


def indexes(value):
    if value is None:
        return None
    result = []
    for part in value.split(","):
        if "-" in part:
            start, end = map(int, part.split("-", 1))
            result.extend(range(start, end + 1))
        else:
            result.append(int(part))
    return result


def main():
    parser = argparse.ArgumentParser(description="원문 누락 검사와 검사 후 본문 전달")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("prepare")
    p.add_argument("--source", required=True)
    p.add_argument("--contract", required=True)
    p.add_argument("--protected", help="정확히 보존할 문단 번호. 예: 1,3-4. 생략하면 전체.")
    p.add_argument("--min-added-chars", type=int, default=0)
    for name in ("verify", "publish"):
        p = commands.add_parser(name)
        p.add_argument("--contract", required=True)
        p.add_argument("--candidate", required=True)
        if name == "publish":
            p.add_argument("--output", required=True)
    p = commands.add_parser("abort")
    p.add_argument("--contract", required=True)
    p.add_argument("--reason", required=True)
    p = commands.add_parser("hook")
    p.add_argument("--state-dir")
    p.add_argument("--max-corrections", type=int, default=3)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            target = Path(args.contract)
            if target.resolve() == Path(args.source).resolve() or target.exists():
                raise ValueError("기존 파일을 보존 계약으로 덮어쓸 수 없습니다.")
            job = prepare(read_text(args.source), indexes(args.protected), args.min_added_chars, args.source)
            save(target, job)
            result = {"status": "PREPARED", "contract": str(target.resolve()), "source_sha256": job["source_sha256"]}
        elif args.command == "hook":
            if args.max_corrections < 0:
                raise ValueError("재작성 횟수는 0 이상이어야 합니다.")
            result = hook(json.load(sys.stdin), args.state_dir, args.max_corrections)
        elif args.command == "abort":
            if not args.reason.strip():
                raise ValueError("중단 이유가 필요합니다.")
            job = load(args.contract)
            job.update(status="ABORTED", abort_reason=args.reason.strip())
            save(args.contract, job)
            result = {"status": "ABORTED", "reason": job["abort_reason"]}
        else:
            job = load(args.contract)
            candidate = read_text(args.candidate)
            result = publish(job, candidate, args.output, args.contract) if args.command == "publish" else verify(job, candidate)[0]
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        if args.command == "hook":
            print(json.dumps({"continue": False, "stopReason": "원문 보존 검사 오류: " + str(error)}, ensure_ascii=False))
            return 0
        print(json.dumps({"status": "REJECTED", "reason": str(error)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
