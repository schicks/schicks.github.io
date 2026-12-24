# Stages

A library for long-running, mostly IO-bound jobs made of **Stages** that run in a linear order and resume after a crash.

## Language

**Job**:
A named definition of work, which is itself a **Stage**.
_Avoid_: DAG, pipeline, workflow

**Params**:
The input values that, together with the **Job**, identify an **Instance**.

**Instance**:
A **Job** together with one set of **Params**. It is what **Stage Records** belong to.

**Run**:
One attempt by a process to carry out an **Instance**. Later **Runs** pick up what earlier ones wrote.
_Avoid_: Execution

**Stage**:
Work that can be composed with another **Stage**, one after the other, to make a **Stage**.
_Avoid_: Task, operator

**Step**:
A **Stage** that is not composed of others. It is skipped once it has completed.
_Avoid_: Substage, leaf

**Prefix**:
What has completed before a **Step**, through which it reads earlier **Outputs**. Not an S3 key prefix.

**Stage Record**:
The persisted standing of one **Step** in one **Instance**: its status, run count, **Fingerprint**, **Progress** and **Output**. It is shared by all **Runs**.
_Avoid_: Checkpoint, state

**Progress**:
Whatever a **Step** saves while incomplete, for its own recovery. No other **Step** reads it.

**Fingerprint**:
A mark of a **Job's** chain of **Steps** and persisted data shapes, but not its behaviour, used to fail a **Run** early when they no longer match what was written.

**Output**:
The result of a completed **Step**, and the only way one **Step** communicates with another.
_Avoid_: Artifact, XCom
