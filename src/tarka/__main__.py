"""TARKA's offline JSON command line."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from . import deliberate
from .markdown import render_markdown


def _write_output(output, rendered, input_paths):
    output = output.resolve()
    if any(output == path.resolve() or (output.exists() and output.samefile(path)) for path in input_paths):
        raise ValueError("The output path must differ from every input file.")
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=output.parent, delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(rendered)
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _v2():
    from . import solve
    parser = argparse.ArgumentParser(description="Run a v2 task.")
    parser.add_argument("request",type=Path)
    parser.add_argument("-o","--output",type=Path)
    args = parser.parse_args(sys.argv[2:])
    try:
        result = solve(json.loads(args.request.read_text(encoding="utf-8-sig")))
        data = json.dumps(result,indent=2,allow_nan=False)+"\n"
        if args.output:
            _write_output(args.output,data,[args.request])
        else:
            print(data,end="")
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError, RecursionError) as exc:
        parser.exit(2,f"Invalid request {exc}\n")

def main():
    if sys.argv[1:2]==["solve"]:
        return _v2()
    parser = argparse.ArgumentParser(description="Compare options using evidence and weighted criteria.")
    parser.add_argument("decision", type=Path, help="JSON file containing a question and options")
    parser.add_argument("verdicts", type=Path, help="JSON file containing a PRAMAAN verdict report")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("-o", "--output", type=Path, help="Write the decision report to a UTF-8 file")
    args = parser.parse_args()
    try:
        report = deliberate(
            json.loads(args.decision.read_text(encoding="utf-8-sig")),
            json.loads(args.verdicts.read_text(encoding="utf-8-sig")),
        )
        rendered = render_markdown(report) if args.format == "markdown" else json.dumps(report, indent=2) + "\n"
        if args.output:
            _write_output(args.output, rendered, [args.decision, args.verdicts])
        else:
            sys.stdout.buffer.write(rendered.encode("utf-8"))
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(2, f"tarka: {error}\n")


if __name__ == "__main__":
    main()
