# Stages: design for a first version

Terms are defined in [GLOSSARY.md](./GLOSSARY.md). This replaces Airflow for long-running, mostly IO-bound Jobs whose stages run in a linear order, deployed as a Python script to ECS, AWS Batch or similar.

## Layers

1. **Persisted dataclass.** A small primitive that only saves and loads a dataclass through a backend.
2. **Stage.** Built on the primitive. A Stage is itself the persisted dataclass, so its persisted form is its Stage Record.

## Stages

- `a.then(b)` takes two Stages and returns a Stage. A Job is a Stage, registered under an explicit name.
- An author writes a Step: a Stage with its own `run()`, which does only that Step's work. A composed Stage has no `run()` of its own, record or name.
- Composition is linear and associative, so every Job is a flat chain of Steps, and a sub-chain is an ordinary value that can be reused. There is no messaging and no shared state.
- A Step reads the Params and, through its Prefix, the Outputs of the Steps before it, with static types. It declares only as far back as it reads, and reaches further back by position (`prefix.prefix.output`).
- A Step may store any fields it likes as Progress, save them while running and read them on restart. Fan-out and its recovery are the Step's responsibility.

## Stage Record

Each Step has one. A Step is itself the persisted dataclass.

| Field       | Meaning                                          |
| ----------- | ------------------------------------------------ |
| status      | `started` or `done`; no record means never started |
| run count   | incremented when the Step starts                 |
| fingerprint | see below                                        |
| output      | set when the Step completes                      |
| progress    | the Step's own fields                            |

The address is `{job}/{params_hash}/{step}`. A Step's name comes from its class name, so two Steps of one class in a Job is an error when the Job loads. A Job is done when all its Steps are.

## Execution

- The one guarantee: a Step is not re-executed after it completes. An incomplete Step may run again, so its author is responsible for making side effects safe to repeat.
- There is no `failed` status, stored error or retry policy. An exception exits the process nonzero and the traceback goes to logs. A retry is a new Run.
- Runners should avoid concurrent Runs of one Instance. Writes are conditional, so a stale writer fails instead of overwriting. There is no lease or heartbeat, so overlapping Runs can still repeat side effects.

## Fingerprint

One Fingerprint covers the whole Job: its chain of Steps (names and order) and persisted data shapes, not its behaviour. The chain is known without running anything, so a Run checks existing records before executing anything and fails on a mismatch. A behaviour fix resumes normally. A change to structure or shape, even appending a Step, needs a clean space for that Instance, cleared by hand in the backend.

## Backends and command line

- Storage sits behind a backend interface with conditional writes. S3 is the real one. A local filesystem one lets a Job run as a script and must reject stale writes the same way.
- One entry point holds many Jobs: `python main.py run <job> --params '{…}'`.

## Out of scope

Resetting Stages, scheduling, retry policy, alerting, a UI, per-Job resources or secrets, and an infrastructure manifest. The chain stays statically declared so a manifest can be generated later.

## To settle while building

- The name `Step`.
- How a Step receives Params with static types.
- Ergonomics of the Prefix: its type grows with the distance read back (`After[After[object, list[str]], int]`), and a change inside a reused sub-chain can break a later Step's positional read, which the type checker reports.
- How Params are serialised before hashing.
- What exactly goes into the Fingerprint.
