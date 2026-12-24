# Stages

A library for long-running, mostly IO-bound jobs made of **Stages** that run in a linear order and resume after a crash.

## Language

**Job**:
A named definition of work, which is itself a **Stage**.
_Avoid_: DAG, pipeline, workflow

**App**:
A set of **Jobs** together with where their **Stage Records** are kept.

**Params**:
The input values that, together with the **Job**, identify an **Instance**.

**Instance**:
A **Job** together with one set of **Params**. It is what **Stage Records** belong to.

**Run**:
One attempt by a process to carry out an **Instance**. Later **Runs** pick up what earlier ones wrote.
_Avoid_: Execution

**Timeout**:
The longest one **Run** of a **Job** may last. An **Instance** left unfinished and quiet for longer is dead.

**Stage**:
Work that takes what the **Stage** before it hands on and produces an **Output**. Two **Stages** composed, one after the other, are a **Stage**.
_Avoid_: Step, substage, task, operator

**Prefix**:
What the previous **Stage** hands to the next: its **Output**, which may carry earlier ones forward. Not an S3 key prefix.

**Stage Record**:
The persisted standing of one uncomposed **Stage** in one **Instance**: its status, run count, **Fingerprint**, **Progress** and **Output**. It is shared by all **Runs**.
_Avoid_: Checkpoint, state

**Progress**:
Whatever a **Stage** saves while incomplete, for its own recovery. No other **Stage** reads it.

**Fingerprint**:
A mark of a **Job's** chain of **Stages** and persisted data shapes, but not its behaviour, used to fail a **Run** early when they no longer match what was written.

**Output**:
The result of a completed **Stage**, and the only way one **Stage** communicates with another.
_Avoid_: Artifact, XCom
