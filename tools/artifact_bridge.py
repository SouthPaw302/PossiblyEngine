"""Local CLI for the native artifact panel. No shell, network, or solver-state writes."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        from possibly.artifact_analysis import analyze
        print(json.dumps(analyze(args.source, args.output), allow_nan=False))
        return 0
    except Exception as exc:
        print(json.dumps({"error": str(exc)}))
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
