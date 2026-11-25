"""Execute the audited Maestro Seed-VC adapter on an ARTIFEX-owned job."""

import sys
from pathlib import Path


def run(adapter: Path, cli: Path, models: Path, job: Path) -> None:
    sys.path.insert(0, str(adapter))
    from voice_conversion_contract import CLI, MODEL, SEPARATOR
    from voice_conversion_runtime import main

    if CLI.resolve() != cli or MODEL.parent.resolve() != models or SEPARATOR.parent.resolve() != models:
        raise ValueError("Seed-VC assets differ from the audited runtime")
    main(job)


if __name__ == "__main__":
    try:
        run(*(Path(item).resolve(strict=True) for item in sys.argv[1:]))
    except (InterruptedError, KeyboardInterrupt):
        raise SystemExit(130)
    except Exception as error:
        print(type(error).__name__, file=sys.stderr)
        raise SystemExit(2)
