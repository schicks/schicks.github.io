# Prototype: typed Prefix

Throwaway code answering one question: can type checkers see the Outputs of earlier Stages through composition? They can. It has no persistence or execution and does not cover composites.

`chain.py` includes wrong orderings marked with ignore comments. Both checkers are set to report an unused ignore, so a clean result means valid chains pass and wrong ones are rejected.

```sh
pip install mypy==2.5.0 pyright==1.1.414
mypy --strict --warn-unused-ignores chain.py
pyright chain.py
```
