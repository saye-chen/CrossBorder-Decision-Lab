"""Read pinned professional sources from the physical checkout. No shell or network."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = "governance/interaction/interaction-governance.md"


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def catalog():
    return json.loads((ROOT / "governance/materials.json").read_text())


def source(rel):
    for attempt in range(3):
        try:
            return read_source(rel)
        except OSError as exc:
            print(f"read failure {attempt + 1}/3 {rel}: {exc}", file=sys.stderr)
            if attempt == 2:
                raise


def read_source(rel):
    p = (ROOT / rel).resolve(strict=True)
    if p.relative_to(ROOT).as_posix() != rel or not p.is_file():
        raise ValueError(rel)
    text = p.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(rel)
    return text


def plan(codes):
    owners = set(codes)
    if not owners or owners - set(catalog()) or len(codes) != len(owners):
        raise ValueError("declare distinct registered owners")
    if len(owners - {"COPO", "ECAE", "LCCA"}) > 1:
        owners.add("COPO")
    return sorted(owners)


def packet(codes):
    entries = catalog()
    parts = {"policy": source(POLICY)}
    for code in plan(codes):
        spec = entries[code]
        body = source(spec["path"])
        if digest(body) != spec["sha256"]:
            raise ValueError("material drift: " + code)
        parts[code] = (
            code
            + " "
            + spec["path"]
            + " "
            + spec["sha256"]
            + "\n"
            + spec["duty"]
            + "\n"
            + body
        )
    return parts


def main(args):
    if "--case" not in args:
        print("\n\n".join(packet(args).values()))
        return
    import argparse

    sys.path.insert(0, str(ROOT / "scripts"))
    from domain_plan import chapter, dispatch
    from execute_case import OWNERS, unique

    parser = argparse.ArgumentParser()
    parser.add_argument("--case", type=Path, required=True)
    question = parser.add_mutually_exclusive_group(required=True)
    question.add_argument("--question")
    question.add_argument("--question-file", type=Path)
    parser.add_argument("--entry", required=True, choices=["SKILL.md"])
    parser.add_argument("--layer", choices=("all", "core", "deep"), default="all")
    parser.add_argument("--only")
    parser.add_argument("extra", nargs="*")
    opt = parser.parse_args(args)
    if opt.question_file:
        if opt.question_file.is_symlink() or not opt.question_file.is_file():
            raise ValueError("local question required")
        opt.question = opt.question_file.read_text(encoding="utf-8")
    if not opt.question.strip():
        raise ValueError("empty question")
    case = json.loads(opt.case.read_text(), object_pairs_hook=unique)
    task = case["task"]
    if case.get("synthetic") is not True or task not in OWNERS:
        raise ValueError("unsupported synthetic task")
    route = dispatch(task, opt.question, OWNERS[task], opt.extra)
    from method_reading import passages

    codes = route["materials"]
    if opt.only:
        if opt.only not in codes:
            raise ValueError("unassigned material")
        codes = [opt.only]
    sections = []
    if opt.layer != "deep":
        sections.extend(
            chapter(code, opt.entry) for code in codes if code in route["owners"]
        )
        sections.extend(packet(codes).values())
    if opt.layer != "core":
        sections.extend(passages(task, codes).values())
    print(json.dumps(route, ensure_ascii=False))
    print("\n\n".join(sections))
    print("END MATERIALS", digest("\n".join(sections)))


if __name__ == "__main__":
    main(sys.argv[1:])
