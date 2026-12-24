# Stages: design for a first version

Terms are defined in [GLOSSARY.md](./GLOSSARY.md). This replaces Airflow for long-running, mostly IO-bound Jobs whose stages run in a linear order, deployed as a Python script to ECS, AWS Batch or similar.

## Layers

Each layer is separable from the ones above it.

1. **Persisted dataclass.** Saves and loads one dataclass through a backend.
2. **Stage.** Declares work and composes it. It knows nothing about storage.
3. **App.** Takes named Jobs and a backend, runs them with skipping and resuming, and gives them a command line. It stores each Stage's Stage Record as a persisted dataclass.

## Stages

A Stage has a Params type, takes what the Stage before it handed on (its Prefix) and returns an Output:

```python
class Stage(Generic[Params, In, Out]):  # Params is contravariant
    def run(self, params: Params, prefix: In) -> Out: ...
    def then(self, nxt: Stage[Params, Out, Next]) -> Stage[Params, In, Next]: ...
```

- `run()` does nothing by default, which is only valid where the Output is `None`.
- The App reads the Params and Output types from `run()`'s annotations, so a Stage it runs needs concrete ones.
- `a | b` is `a.then(b)`.
- `lift(function)` makes a Stage from a named function of `(params, prefix)`. The function's name is the Stage's name, its annotations are the types and its return value is the persisted Output. It has no Progress; subclass `Stage` for that.
- `a.then(b)` returns a Stage whose `run()` only calls `a` and `b`. A Job is a Stage, registered under an explicit name.
- Composition is linear, so every Job is a flat chain of uncomposed Stages, and a sub-chain is an ordinary value that can be reused. There is no messaging and no shared state.
- `b` may ask less of Params than `a` provides, never more, and the composed Stage takes `a`'s Params. So grouping can matter: a sub-chain headed by a Stage with narrow Params cannot take a later Stage that needs more.
- A Stage sees exactly the previous Output. To keep earlier data available, a Stage carries it forward, for example by returning `After(prefix, value)`.
- A Stage's dataclass fields are its Progress: it may `save()` them while running and reads them on restart. Anything that configures a Job belongs in Params. Fan-out and its recovery are the Stage's responsibility.

## Stage Record

Each uncomposed Stage has one, and a composed Stage has none.

| Field       | Meaning                                          |
| ----------- | ------------------------------------------------ |
| status      | `started` or `done`; no record means never started |
| run count   | incremented when the Stage starts                |
| fingerprint | see below                                        |
| output      | set when the Stage completes                     |
| progress    | the Stage's own fields                           |
| params      | the Instance's Params, readable                   |
| times       | when the Stage first started and was last written |

The address is `{job}/{params_hash}/{stage}`. A Stage's name comes from its class name, or its function's when lifted, so two Stages of one class in a Job is an error when the Job loads. A Job is done when all its Stages are. An `After(prefix, value)` Output saves only the value, so records do not repeat the history. Params cannot contain sets, which have no stable order to hash.

## Execution

- The one guarantee: a Stage is not re-executed after it completes. An incomplete Stage may run again, so its author is responsible for making side effects safe to repeat.
- There is no `failed` status, stored error or retry policy. An exception exits the process nonzero and the traceback goes to logs. A retry is a new Run.
- Runners should avoid concurrent Runs of one Instance. Writes are conditional, so a stale writer fails instead of overwriting. There is no lease or heartbeat, so overlapping Runs can still repeat side effects.

## Fingerprint

One Fingerprint covers the whole Job: its chain of Stages (names and order) and persisted data shapes, not its behaviour. The chain is known without running anything, so a Run checks existing records before executing anything and fails on a mismatch. A behaviour fix resumes normally. A change to structure or shape, even appending a Stage, needs a clean space for that Instance, cleared by hand in the backend.

## Backends and command line

- Storage sits behind a backend interface with conditional writes. S3 is the real one. A local filesystem one lets a Job run as a script and rejects stale writes the same way. S3 is the `s3` extra, using `If-Match` and `If-None-Match` on each write.
- One App holds many Jobs: `python main.py run <job> --params '{…}'`.

## Timeout

A Job may declare the longest one Run may last: `Job(stage, timeout=…, grace=…)`. Each Run gets the whole timeout. At the timeout `TimedOut`, which is not an `Exception`, is raised in the Run so it can clean up. After the grace period the process is killed. Nothing is recorded: the Stage stays `started`, and a later Run resumes it.

It uses `SIGALRM`, so a Job with a timeout runs only on Unix and on the main thread.

## Status

`status <job>` lists the 20 most recently written Instances, newest first (`--limit N`, or 0 for all), and `--params` shows one Instance's Stages. Recency is the backend's modification time, so only the listed Instances' records are read, though every key is still listed. It only reads, and knows nothing of what is running. An unfinished Instance is `incomplete`, or `dead` once it has been quiet for longer than the Job's timeout and grace period: every Run that could have written it must have ended. With no timeout it is never `dead`. This assumes the clocks agree. An Instance written by a differently shaped Job is `outdated`.

The history is per Stage, not per Run: how often each Stage started, when it first did and when it was last written. A Run that skips everything leaves no trace.

## Out of scope

Resetting Stages, scheduling, retry policy, alerting, a UI, per-Job resources or secrets, and an infrastructure manifest. The chain stays statically declared so a manifest can be generated later.

## To settle while building

- Ergonomics of carrying data forward: reading far back is positional (`prefix.prefix.output`), and the types grow with the distance.
- The Fingerprint is taken from the types' JSON schema, so renaming a persisted dataclass changes it.
