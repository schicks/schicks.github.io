# Stages

Long-running Jobs as a linear chain of Stages that resume after a crash. See [SPEC.md](./SPEC.md) and [GLOSSARY.md](./GLOSSARY.md). See `examples/export.py` for a whole Job.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest && mypy && pyright

CRASH_AFTER=2 python examples/export.py run export --params '{"day": "2026-01-01"}'
python examples/export.py run export --params '{"day": "2026-01-01"}'

python examples/export.py status export             # the 20 most recent
python examples/export.py status export --limit 0   # all
python examples/export.py status export --params '{"day": "2026-01-01"}'
```

| Module         | What it does                                  | Knows about |
| -------------- | --------------------------------------------- | ----------- |
| `stage.py`     | `Stage`, `then` or `\|`, `After`               | nothing else |
| `lift.py`      | a function as a `Stage`                       | stages      |
| `backend.py`   | `Backend` with conditional writes, local disk | nothing else |
| `s3.py`        | the same `Backend` on a bucket                | backends    |
| `persisted.py` | saves and loads one dataclass                 | backends    |
| `runner.py`    | skipping, resuming, Fingerprints              | all of those |
| `job.py`, `deadline.py` | a Job's timeout, and enforcing it     | stages      |
| `status.py`    | reads records back, without writing           | runner      |
| `app.py`       | Jobs on a backend, with a command line        | runner      |

## Writing a Job

```python
@lift
def count(params: Export, prefix: list[str]) -> int:
    return len(prefix)

job = Download() | count
```

Subclass `Stage` when it needs Progress, as `Download` does. A lifted function's name is its record's name, so renaming it changes the Fingerprint.

## Timeouts

```python
App(backend, {"export": Job(Download() | count, timeout=timedelta(minutes=50))})
```

A Run that reaches the timeout gets `TimedOut` raised in it, so `finally` blocks and context managers run. If it is still going after the grace period (30 seconds by default), the process is killed. The CLI exits 124, unless threads a Stage left running are still alive after the grace period, when the signal ends the process. Catch `TimedOut` only to clean up, and re-raise it.

## Deploying

See [deploy/](./deploy/README.md) for a sample AWS Batch job.

## S3

Install the extra (`pip install -e '.[s3]'`) and give the App an `S3Backend(bucket, prefix)` from `stages.s3`. The example takes `STAGES_ROOT=s3://bucket/prefix`.

The role running a Job needs `s3:GetObject`, `s3:PutObject` and `s3:ListBucket`. Without `ListBucket`, S3 reports a missing record as access denied.

If the SDK retries a write that had in fact succeeded, the retry is refused and the Run fails with `Conflict`. The next Run resumes normally.

The tests use a fake S3 ([moto](https://github.com/getmoto/moto)), so they have not run against AWS.

`tests/typing_checks.py` is never run: mypy and pyright check which wirings are accepted and rejected.
