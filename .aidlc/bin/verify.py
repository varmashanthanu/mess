"""Deterministic verification with parallel ordered lanes and content-bound evidence."""

import argparse
import datetime as dt
import fcntl
import fnmatch
import json
import os
import re
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lib import (
    Error,
    active,
    config,
    digest,
    feature_dir,
    fingerprint,
    git,
    load_state,
    locked,
    normalized,
    now,
    plan_check,
    read,
    root_at,
    secret,
    sync,
    write,
)


def matches(path, patterns):
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def changed_files(root, base):
    # No renames: both deleted source and added destination require scope approval.
    changed = git(root, "diff", "--name-only", "--no-renames", "-z", base, binary=True)
    extra = git(root, "ls-files", "--others", "--exclude-standard", "-z", binary=True)
    paths = sorted(set(filter(None, (changed + extra).decode().split("\0"))))
    for path in paths:
        normalized(root, path)
        if secret(root, path):
            raise Error("Changed secret cannot be verified")
    return paths


def scope_check(root, plan, changed):
    listed = {item["path"] for item in plan["files"]}
    extra = set(changed) - listed
    if extra:
        raise Error("Changes outside approved plan: " + ", ".join(sorted(extra)))
    return [
        f"Planned test not touched: {item['path']}"
        for item in plan["tests"]
        if item["path"] not in changed
    ]


def context_check(root, cfg, changed):
    deleted = [p for p in changed if not (root / p).exists()]
    files = set(cfg.get("context_files", []))
    tracked = git(
        root,
        "ls-files",
        "--cached",
        "--others",
        "--exclude-standard",
        "-z",
        binary=True,
    )
    files.update(p for p in tracked.decode().split("\0") if Path(p).name == "AGENTS.md")
    for name in sorted(files):
        normalized(root, name)
        if secret(root, name):
            raise Error("Secret configured as context")
        path = root / name
        if not path.is_file():
            continue
        text = path.read_text()
        for old in deleted:
            # Root-relative references plus local references within nested context docs.
            relative = os.path.relpath(root / old, path.parent)
            for ref in {old, relative}:
                if re.search(
                    r"(?<![\w./-])" + re.escape(ref) + r"(?=[:#\s)`\]>]|$)", text
                ):
                    raise Error(f"{name} still references removed path {old}")


def test_targets(root, area, changed):
    targets = set()
    for name in changed:
        if not name.startswith(area + "/"):
            continue
        path = root / name
        if area == "frontend":
            candidate = (
                path if name.endswith(".spec.ts") else path.with_suffix(".spec.ts")
            )
            if candidate.is_file():
                targets.add(candidate.relative_to(root / area).as_posix())
            else:
                return (
                    []
                )  # Missing sibling spec: full suite, never a silent no-test pass.
        else:
            if path.name == "tests.py" or (
                "tests" in path.parts and path.suffix == ".py"
            ):
                if path.is_file():
                    targets.add(path.relative_to(root / area).as_posix())
                    continue
            for parent in path.parents:
                if parent == root or not parent.is_relative_to(root / area):
                    return []
                nearby = [
                    p for p in (parent / "tests", parent / "tests.py") if p.exists()
                ]
                if nearby:
                    targets.update(
                        p.relative_to(root / area).as_posix() for p in nearby
                    )
                    break
            else:
                return []
    return sorted(targets)


def expand_command(root, command, changed, base, full):
    cwd = root / command.get("cwd", ".")
    area = command.get("area", "")
    selected = [
        p
        for p in changed
        if (root / p).is_file() and matches(p, command.get("files", command["when"]))
    ]

    def rel(names):
        return [os.path.relpath(root / p, cwd) for p in names]

    tests = [
        p
        for p in selected
        if Path(p).name == "tests.py" or "/tests/" in p or p.endswith(".spec.ts")
    ]
    targets = [] if full else test_targets(root, area, changed)
    values = {
        "{changed_files}": rel(selected),
        "{changed_source_files}": rel([p for p in selected if p not in tests]),
        "{changed_test_files}": rel(tests),
        "{test_dirs}": targets,
        "{base}": [base],
    }
    if command.get("target_style") == "angular":
        values["{test_dirs}"] = [f"--include={p}" for p in targets]
    result = []
    for part in command["argv"]:
        result.extend(values.get(part, [part]))
    return result, cwd, selected


def known_failure(root, command, result, cfg):
    if result["exit_code"] != 1 or not command.get("junit"):
        return []
    path = root / command["junit"]
    if not path.is_file():
        return []
    try:
        document = ET.parse(path).getroot()
        if document.findall(".//error") or any(
            int(s.get("errors", "0")) for s in document.iter("testsuite")
        ):
            return []
        failed = [
            case
            for case in document.iter("testcase")
            if case.find("failure") is not None
        ]
        known = {
            entry["test"]: entry
            for entry in cfg.get("known_failures", [])
            if entry.get("reason", "").strip()
            and dt.date.fromisoformat(entry["expires"])
            >= dt.datetime.now(dt.timezone.utc).date()
        }
        ids = [
            f"{case.get('classname', '')}::{case.get('name', '')}" for case in failed
        ]
        if not ids or not all(name in known for name in ids):
            return []
        return [known[name] for name in ids]
    except (ET.ParseError, ValueError, KeyError):
        return []


def run_process(argv, cwd, env, logfile, timeout):
    start = time.time()
    with logfile.open("w") as output:
        try:
            process = subprocess.Popen(
                argv,
                cwd=cwd,
                env=env,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                code = 124
        except OSError as exc:
            output.write(str(exc))
            code = 127
    return {
        "exit_code": code,
        "started": start,
        "finished": time.time(),
        "seconds": round(time.time() - start, 3),
    }


def lanes_run(root, cfg, changed, base, full, directory):
    groups = {}
    for command in cfg["commands"]:
        if any(matches(p, command["when"]) for p in changed) and (
            full or not command.get("full_only")
        ):
            groups.setdefault(tuple(command["when"]), []).append(command)
    env = os.environ.copy()
    env.update(CI="true", NG_CLI_ANALYTICS="false", PYTHONDONTWRITEBYTECODE="1")
    # Resolve installed dependencies without relying on an interactive shell profile.
    env["PATH"] = str(root / "backend/.venv/bin") + os.pathsep + env.get("PATH", "")
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if chrome.exists():
        env.setdefault("CHROME_BIN", str(chrome))

    def lane(commands):
        results, blocked = [], False
        for command in commands:
            name = command["name"]
            argv, cwd, selected = expand_command(root, command, changed, base, full)
            if blocked or (command.get("only_changed") and not selected):
                results.append(
                    {
                        "name": name,
                        "status": "skipped",
                        "reason": (
                            "blocked lane" if blocked else "no matching existing files"
                        ),
                    }
                )
                continue
            log = directory / f"{name}.log"
            result = {
                "name": name,
                "argv": argv,
                "log": log.relative_to(root).as_posix(),
                **run_process(argv, cwd, env, log, command.get("timeout", 300)),
            }
            accepted = known_failure(root, command, result, cfg)
            result["known_failures"] = accepted
            result["status"] = (
                "passed" if result["exit_code"] == 0 or accepted else "failed"
            )
            results.append(result)
            if result["status"] == "failed" and command.get("blocks_area"):
                blocked = True
        return results

    with ThreadPoolExecutor(max_workers=max(1, len(groups))) as pool:
        return [
            result for results in pool.map(lane, groups.values()) for result in results
        ]


def report_path(root, raw, prefix):
    candidate = Path(raw.replace("\\", "/"))
    if candidate.is_absolute():
        try:
            name = candidate.relative_to(root).as_posix()
        except ValueError as exc:
            raise Error("Coverage references a file outside the repository") from exc
    else:
        name = candidate.as_posix()
        if prefix and not name.startswith(prefix + "/"):
            name = f"{prefix}/{name}"
    return normalized(root, name)


def normalize_report(root, report, destination):
    source = root / report["path"]
    if not source.is_file():
        raise Error(f"Missing fresh coverage report: {report['path']}")
    paths = set()
    if report["format"] == "cobertura":
        tree = ET.parse(source)
        for element in tree.findall(".//class"):
            name = report_path(
                root, element.attrib["filename"], report.get("path_prefix", "")
            )
            element.set("filename", name)
            paths.add(name)
        sources = tree.getroot().find("sources")
        if sources is not None:
            sources.clear()
            ET.SubElement(sources, "source").text = "."
        tree.write(destination, encoding="utf-8", xml_declaration=True)
    elif report["format"] == "lcov":
        # diff-cover rejects mixed LCOV/XML inputs. Convert LCOV line hits to
        # Cobertura so both areas participate in one combined changed-line score.
        records, current = {}, None
        for line in source.read_text().splitlines():
            if line.startswith("SF:"):
                current = report_path(root, line[3:], report.get("path_prefix", ""))
                paths.add(current)
                records.setdefault(current, {})
            elif line.startswith("DA:"):
                if current is None:
                    raise Error("LCOV line data has no source file")
                number, hits = map(int, line[3:].split(",")[:2])
                if number < 1 or hits < 0:
                    raise Error("Invalid LCOV line or hit count")
                records[current][number] = max(hits, records[current].get(number, 0))
            elif line == "end_of_record":
                current = None
        document = ET.Element("coverage")
        ET.SubElement(ET.SubElement(document, "sources"), "source").text = "."
        package = ET.SubElement(
            ET.SubElement(document, "packages"), "package", name="frontend"
        )
        classes = ET.SubElement(package, "classes")
        for name, hits_by_line in sorted(records.items()):
            lines = ET.SubElement(
                ET.SubElement(classes, "class", filename=name, name=name), "lines"
            )
            for number, hits in sorted(hits_by_line.items()):
                ET.SubElement(lines, "line", number=str(number), hits=str(hits))
        ET.ElementTree(document).write(
            destination, encoding="utf-8", xml_declaration=True
        )
    else:
        raise Error("Unknown coverage format")
    return paths


def coverage_check(root, cfg, changed, base, directory):
    measured = [
        p
        for p in changed
        if (root / p).is_file()
        and Path(p).suffix in cfg["coverage_extensions"]
        and not matches(p, cfg["coverage_exclude"])
    ]
    reports, represented = [], set()
    for index, report in enumerate(cfg["coverage_reports"]):
        if any(matches(p, report["when"]) for p in changed):
            dest = directory / f"normalized-{index}.xml"
            represented.update(normalize_report(root, report, dest))
            reports.append(str(dest))
    missing = set(measured) - represented
    if missing:
        raise Error(
            "Changed source absent from coverage reports: " + ", ".join(sorted(missing))
        )
    if not measured:
        return {
            "status": "passed",
            "measured_files": [],
            "reason": "no measured changed source",
        }
    if not reports:
        raise Error("No coverage reports for changed source")
    output = directory / "diff-cover.json"
    argv = [
        str(root / "backend/.venv/bin/diff-cover"),
        *reports,
        "--compare-branch",
        base,
        "--include-untracked",
        "--fail-under",
        str(cfg["coverage_threshold"]),
        "--format",
        f"json:{output}",
        "--include",
        *measured,
    ]
    result = run_process(
        argv, root, os.environ.copy(), directory / "diff-cover.log", 60
    )
    if result["exit_code"]:
        raise Error("Changed-line coverage failed; see diff-cover.log")
    return {
        "status": "passed",
        "threshold": cfg["coverage_threshold"],
        "measured_files": measured,
        "reports": [str(Path(p).relative_to(root)) for p in reports],
        "summary": read(output),
    }


def cache_valid(previous, fp, config_hash, approvals, full):
    if (
        not previous
        or previous.get("status") != "passed"
        or previous.get("fingerprint") != fp
        or previous.get("config_hash") != config_hash
        or previous.get("approvals") != approvals
        or (full and not previous.get("full"))
    ):
        return False
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    return all(
        failure["expires"] >= today
        for command in previous.get("commands", [])
        for failure in command.get("known_failures", [])
    )


def verify(root, full=False):
    # Serialize verification: coverage reports are intentionally fixed paths.
    work = root / ".aidlc/work"
    work.mkdir(parents=True, exist_ok=True)
    with (work / ".verify.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with locked(root):
            state = sync(root, load_state(root))
            if state["phase"] != "EXECUTE":
                raise Error("Verification requires approved, unchanged intent and plan")
            plan = plan_check(root, state)
        cfg = config(root)
        directory = feature_dir(root, state["id"])
        approvals = {
            key: value["sha256"]
            for key, value in state["approvals"].items()
            if key in ["intent", "plan"]
        }
        config_hash = digest(json.dumps(cfg, sort_keys=True).encode())
        result = {
            "status": "failed",
            "at": now(),
            "full": full,
            "config_hash": config_hash,
            "approvals": approvals,
            "commands": [],
            "warnings": [],
            "reused": False,
        }
        try:
            fp = fingerprint(root)
            result["fingerprint"] = fp
            changed = changed_files(root, fp["merge_base"])
            result["changed_files"] = changed
            result["warnings"] = scope_check(root, plan, changed)
            unsupported = [
                p for p in changed if matches(p, cfg.get("unsupported_paths", []))
            ]
            if unsupported:
                raise Error(
                    "No verification lane configured for: " + ", ".join(unsupported)
                )
            previous = (
                read(directory / "verify.json")
                if (directory / "verify.json").exists()
                else None
            )
            if cache_valid(previous, fp, config_hash, approvals, full):
                previous.update(reused=True, at=now(), warnings=result["warnings"])
                write(directory / "verify.json", previous)
                return previous
            # Remove both coverage and JUnit reports before launching commands.
            for report in cfg["coverage_reports"]:
                path = normalized(root, report["path"])
                (root / path).unlink(missing_ok=True)
            for command in cfg["commands"]:
                if command.get("junit"):
                    (root / normalized(root, command["junit"])).unlink(missing_ok=True)
            result["commands"] = lanes_run(
                root, cfg, changed, fp["merge_base"], full, directory
            )
            if any(command["status"] == "failed" for command in result["commands"]):
                raise Error("One or more verification commands failed")
            result["coverage"] = coverage_check(
                root, cfg, changed, fp["merge_base"], directory
            )
            context_check(root, cfg, changed)
            with locked(root):
                current = sync(root, load_state(root))
                if (
                    active(root) != state["id"]
                    or current["phase"] != "EXECUTE"
                    or {
                        k: v["sha256"]
                        for k, v in current["approvals"].items()
                        if k in approvals
                    }
                    != approvals
                ):
                    raise Error(
                        "Approval or active feature changed during verification"
                    )
            if (
                fingerprint(root) != fp
                or digest(json.dumps(config(root), sort_keys=True).encode())
                != config_hash
            ):
                raise Error(
                    "Diff or verification configuration changed during verification; rerun"
                )
            result["status"] = "passed"
        except (Error, OSError, ValueError, KeyError, ET.ParseError) as exc:
            result["error"] = str(exc)
        write(directory / "verify.json", result)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    try:
        result = verify(root_at(), args.full)
        print(json.dumps(result, indent=2))
        sys.exit(0 if result["status"] == "passed" else 1)
    except (Error, OSError, ValueError) as exc:
        print(f"AIDLC: {exc}", file=sys.stderr)
        sys.exit(1)
