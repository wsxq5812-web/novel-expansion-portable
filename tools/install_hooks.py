"""Merge the optional local Codex delivery hooks without replacing other hooks."""
from copy import deepcopy
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MARKER = "원문 보존 검사 · NE-DELIVERY-1"
EVENTS = ("UserPromptSubmit", "Stop")


def merged(existing, script, python, remove=False):
    if not isinstance(existing, dict):
        raise ValueError("기존 훅 설정은 JSON 객체여야 합니다.")
    result = deepcopy(existing)
    hooks = result.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError("기존 hooks 값이 객체가 아닙니다.")
    arguments = [str(python), str(script), "hook"]
    for event in EVENTS:
        groups = hooks.get(event, [])
        if not isinstance(groups, list):
            raise ValueError("기존 훅 이벤트의 형식이 다릅니다: " + event)
        kept = []
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                raise ValueError("기존 훅 그룹의 형식이 다릅니다.")
            filtered = [item for item in group["hooks"] if not (isinstance(item, dict) and item.get("statusMessage") == MARKER)]
            if filtered:
                kept.append({**group, "hooks": filtered})
        if not remove:
            kept.append({"hooks": [{"type": "command", "command": shlex.join(arguments),
                                    "commandWindows": subprocess.list2cmdline(arguments),
                                    "timeout": 30, "statusMessage": MARKER}]})
        if kept:
            hooks[event] = kept
        else:
            hooks.pop(event, None)
    return result


def main():
    parser = argparse.ArgumentParser(description="로컬 Codex의 원문 보존 훅 설정을 병합합니다.")
    default = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "hooks.json"
    parser.add_argument("--config", type=Path, default=default)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    try:
        # Preserve a configuration symlink and update its target instead.
        config_path = args.config.expanduser().resolve()
        existing = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
        script = ROOT / "skills/expand-fiction/scripts/delivery_guard.py"
        if not script.is_file():
            raise ValueError("먼저 tools/build.py 로 배포 파일을 생성해 주세요.")
        result = merged(existing, script.resolve(), args.python, args.remove)
        text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.dry_run:
            print(text, end="")
            return 0
        config_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=config_path.parent, delete=False) as output:
                temporary = Path(output.name)
                output.write(text)
            os.replace(temporary, config_path)
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)
        print(json.dumps({"status": "REMOVED" if args.remove else "CONFIGURED", "config": str(args.config),
                          "trust": "설치한 로컬 Codex에서 /hooks 를 열어 검토 후 신뢰해야 실행됩니다."}, ensure_ascii=False))
        return 0
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
