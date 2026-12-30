# Contributing

Thanks for your interest in improving qa-boundary-kit.

## Development setup

No dependencies are required beyond Python 3.10+.

```bash
git clone https://github.com/hz936/qa-boundary-kit.git
cd qa-boundary-kit
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Making a change

1. Open an issue first for larger features so we can agree on the spec format.
2. Keep the library dependency-free unless there is a strong reason not to.
3. Add or update tests for every behavior change.
4. Make sure the example in `examples/` still runs.

## Reporting bugs

Please include the JSON spec you used, the command you ran, the output you
got, and the output you expected.
