# Stage Records belong to an Instance and are shared across Runs

A Stage Record is addressed by the Job, a hash of the Params and the Stage's place in the Job, never by anything specific to a Run, so a later Run picks up what earlier ones wrote and skips completed Stages. Hashing lets Params be any shape. The cost is that there is no history per Run, and redoing completed work means deleting records by hand or changing the Params.

## Considered Options

- **A folder per Run**: keeps history, but a retry would have to be told which earlier Run to resume.
- **Readable Params in the address**: easier to browse, but restricts what Params can be.
