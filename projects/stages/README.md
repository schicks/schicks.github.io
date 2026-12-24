# Stages

Long-running Jobs as a linear chain of Stages that resume after a crash. See [SPEC.md](./SPEC.md) and [GLOSSARY.md](./GLOSSARY.md). See `examples/export.py` for a whole Job.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest && mypy && pyright

CRASH_AFTER=2 python examples/export.py run export --params '{"day": "2026-01-01"}'
python examples/export.py run export --params '{"day": "2026-01-01"}'
```

| Module         | What it does                                  | Knows about |
| -------------- | --------------------------------------------- | ----------- |
| `stage.py`     | `Stage`, `then`, `After`                      | nothing else |
| `backend.py`   | `Backend` with conditional writes, local disk | nothing else |
| `persisted.py` | saves and loads one dataclass                 | backends    |
| `runner.py`    | skipping, resuming, Fingerprints              | all of those |
| `app.py`       | Jobs on a backend, with a command line        | runner      |

`tests/typing_checks.py` is never run: mypy and pyright check which wirings are accepted and rejected.
