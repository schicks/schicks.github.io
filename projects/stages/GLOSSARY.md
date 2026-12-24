# Stages

A library for long-running, mostly IO-bound jobs made of stages that run in a linear order and resume after a crash.

## Language

**Job**:
A definition of work, which is itself a single **Stage**.
_Avoid_: DAG, pipeline, workflow

**Params**:
The input values that, together with the **Job**, identify an **Instance**.

**Instance**:
A **Job** together with one set of **Params**. It is what **Stage Records** belong to.

**Run**:
One attempt by a process to carry out an **Instance**. Later **Runs** pick up what earlier ones wrote.
_Avoid_: Execution

**Stage**:
A step of a **Job** that is skipped once it has completed. **Stages** compose only linearly.
_Avoid_: Task, step, operator

**Prefix**:
What comes before a **Stage** in its **Job**, through which it reads earlier **Outputs**. Not an S3 key prefix.

**Substage**:
A **Stage** composed inside another **Stage**, giving it internal recovery points.

**Stage Record**:
The persisted standing of one **Stage** in one **Instance**: its status, run count, **Fingerprint**, **Progress** and **Output**. It is shared by all **Runs**.
_Avoid_: Checkpoint, state

**Progress**:
Whatever a **Stage** with no **Substages** saves while incomplete, for its own recovery. No other **Stage** reads it.

**Fingerprint**:
A mark of a **Job's** **Stage** structure and persisted data shapes, but not its behaviour, used to fail a **Run** early when they no longer match what was written.

**Output**:
The result of a completed **Stage**, and the only way one **Stage** communicates with another.
_Avoid_: Artifact, XCom
