# Prototype: typed composition

Throwaway code answering one question: can `a.then(b)` return a Stage while type checkers still see the Outputs of everything before? They can. It runs in memory, with no persistence or skipping.

- `stage.py`: `Stage` and its `then`, plus `Step`, which authors subclass to add `run()`.
- `example.py`: a Job composed flat, from a reused sub-chain and right-nested, then run. It includes wrong wirings marked with ignore comments.

Both checkers are set to report an unused ignore, so a clean result means valid chains pass and wrong ones are rejected.

```sh
pip install mypy==2.5.0 pyright==1.1.414
mypy --strict --warn-unused-ignores stage.py example.py
pyright stage.py example.py
python example.py
```
