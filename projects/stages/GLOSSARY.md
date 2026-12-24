# Stages

A library for long-running, mostly IO-bound jobs made of stages that run in a linear order and resume after a crash.

## Language

**Job**:
A definition of work, which is itself a single **Stage**.
_Avoid_: DAG, pipeline, workflow

**Params**:
The input values that, together with the **Job**, determine which persisted **Stage Records** apply.

**Run**:
One attempt by a process to carry out a **Job** for some **Params**. Later **Runs** pick up what earlier ones wrote.
_Avoid_: Execution

**Stage**:
A step of a **Job** that is skipped once it has completed. **Stages** compose only linearly.
_Avoid_: Task, step, operator

**Substage**:
A **Stage** composed inside another **Stage**, giving it internal recovery points.

**Stage Record**:
The persisted standing of one **Stage** for some **Params**: its status, retry data and **Output**. It is shared by all **Runs**.
_Avoid_: Checkpoint, state

**Output**:
The result of a completed **Stage**, and the only way one **Stage** communicates with another.
_Avoid_: Artifact, XCom
