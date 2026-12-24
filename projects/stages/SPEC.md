# Stages: design for a first version

Terms are defined in [GLOSSARY.md](./GLOSSARY.md). This replaces Airflow for long-running, mostly IO-bound Jobs whose stages run in a linear order, deployed as a Python script to ECS, AWS Batch or similar.

## Layers

1. **Persisted dataclass.** A small primitive that only saves and loads a dataclass through a backend.
2. **Stage.** Built on the primitive. A Stage is itself the persisted dataclass, so its persisted form is its Stage Record.

## Stages

- A Stage is a class that follows a protocol. It is either a leaf, with its own `run()`, or a composite, which is a fixed, declared list of Substages. A Job is a single Stage.
- Stages compose only linearly. There is no messaging and no shared state.
- A Stage reads the Params and the Outputs of Stages that are guaranteed to have completed before it, with static types, through its Prefix.
- A composite's Output is its last Substage's Output. Its Substages are private to it.
- A leaf may store any fields it likes as Progress, save them while running and read them on restart. Fan-out and its recovery are the leaf's responsibility.

## Stage Record

| Field       | Meaning                                  |
| ----------- | ---------------------------------------- |
| status      | `started` or `done`; no record means never started |
| run count   | incremented when the Stage starts        |
| fingerprint | see below                                |
| output      | set when the Stage completes             |
| progress    | a leaf's own fields                      |

The address is `{job}/{params_hash}/{stage}/{substage}`. Names come from class names, so two sibling Substages of one class is an error when the Job loads.

## Execution

- The one guarantee: a Stage is not re-executed after it completes. An incomplete Stage may run again, so its author is responsible for making side effects safe to repeat.
- There is no `failed` status, stored error or retry policy. An exception exits the process nonzero and the traceback goes to logs. A retry is a new Run.
- Runners should avoid concurrent Runs of one Instance. Writes are conditional, so a stale writer fails instead of overwriting. There is no lease or heartbeat, so overlapping Runs can still repeat side effects.

## Fingerprint

One Fingerprint covers the whole Job: its Stage structure (including names) and persisted data shapes, not its behaviour. A Run checks existing records before executing anything and fails on a mismatch. A behaviour fix resumes normally. A change to structure or shape, even appending a Stage, needs a clean space for that Instance.

## Backends and command line

- Storage sits behind a backend interface with conditional writes. S3 is the real one. A local filesystem one lets a Job run as a script and must reject stale writes the same way.
- One entry point holds many Jobs: `python main.py run <job> --params '{…}'`.
- `reset <job> --params … --from <stage>` deletes that Stage's record and every later one. For a Substage, this includes the records of the composites around it, which would otherwise be skipped.

## Out of scope

Scheduling, retry policy, alerting, a UI, per-Job resources or secrets, and an infrastructure manifest. Stage structure stays statically declared so a manifest can be generated later.

## To settle while building

- How composites are declared so that Substages see the outer Prefix with types intact. The prototype does not cover this.
- Ergonomics of the Prefix: a Stage names the previous class, reaching further back is `self.prefix.prefix`, and the Prefix exposes the earlier Stage's Progress unless its type is narrowed.
- How a Stage receives Params with static types.
- How Params are serialised before hashing.
- What exactly goes into the Fingerprint.
