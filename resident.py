"""One private JSON-lines session per local render. No socket or daemon."""
import argparse
import json
import sys
import time
from pathlib import Path


def serve(model, source, reply, adapter_cls, monitor_cls):
    with monitor_cls() as monitor:
        adapter = adapter_cls(check=monitor.check, progress=lambda stage, info:
                              print(f"[{stage}] {info}", file=sys.stderr, flush=True))
        try:
            adapter.load(model)
            for line in source:
                monitor.check()
                request = json.loads(line)
                output = Path(request["output"])
                if output.exists():
                    raise FileExistsError(output)
                refs = [dict(path=Path(r["path"]), text=r["text"], speaker=r["speaker"])
                        for r in request["references"]]
                started = time.monotonic()
                start_wall = time.time()
                try:
                    metrics = adapter.generate(request["text"], output, references=refs,
                                               part_size=request["part_size"], seed=request["seed"])
                    monitor.check()
                    if not output.is_file() or output.stat().st_size <= 44:
                        raise RuntimeError("Missing or empty WAV")
                    metrics.update(status="audio_generated_unreviewed", resident=True,
                                   elapsed_seconds=time.monotonic() - started,
                                   monitor=[s for s in list(monitor.samples) if s["time"] >= start_wall])
                    output.with_suffix(".metrics.json").write_text(
                        json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
                except BaseException:
                    output.unlink(missing_ok=True)
                    raise
                print("RC_DONE " + request["id"], file=reply, flush=True)
        finally:
            adapter.unload()


if __name__ == "__main__":
    from red_curtain.adapter import DramaAdapter
    from red_curtain.safety import Monitor
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    serve(parser.parse_args().model, sys.stdin, sys.stdout, DramaAdapter, Monitor)
