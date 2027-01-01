# Contributing

The most useful report is a backtest where the verdict looks wrong. Open an issue with the output,
how many variants you tried, and the trades if you can share them. Remove account details first.

## Code

```bash
pip install -e ".[dev]"
pytest
```

- Every bug fix needs a test that fails without it.
- A new check must show that it does not raise the false alarm rate. Run `python examples/calibration.py` and include the numbers.
- Keep the package free of dependencies other than NumPy, so that it keeps running in the browser.

## Website

```bash
sh web/build.sh
python -m http.server -d _site
```

The page runs the same Python package through Pyodide. Every push to `main` publishes it.
