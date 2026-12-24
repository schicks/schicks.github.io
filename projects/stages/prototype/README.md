# Prototype: typed Prefix

Throwaway code answering one question: can type checkers see the Outputs of earlier Stages through composition? They can, including into and out of composites. It has no persistence or execution.

- `chain.py`: leaf Stages composed linearly.
- `composite.py`: composites, whose Substage chain starts from the composite's own Prefix. So Substages read outer Outputs, and later Stages see only the composite's Output.

There is no separate chain type: a chain is its last Stage, linked back through `prefix`. So a protocol for a reusable Stage has to include `then`.

Both files include wrong wirings marked with ignore comments. Both checkers are set to report an unused ignore, so a clean result means valid chains pass and wrong ones are rejected.

```sh
pip install mypy==2.5.0 pyright==1.1.414
mypy --strict --warn-unused-ignores chain.py composite.py
pyright chain.py composite.py
```
