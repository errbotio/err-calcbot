err-calcbot
===========

*This is a plugin for [errbot](https://errbot.io/)
providing a smart calculator, unit converter, and math solver powered by
[Qalculate!](https://qalculate.github.io/) (`qalc`).*


Prerequisites
-------------

This plugin requires `libqalculate` and its command-line tool `qalc` to be installed on the host system.

By default, the plugin looks for `qalc` on `PATH` (falling back to `/usr/bin/qalc`).
To use a custom location, set the `QALC_PATH` environment variable.


Installation
------------

### Using Errbot's `!repos install`

Execute `!repos install errbotio/err-calcbot`.

### Using `pip` (entry point package)

```bash
pip install git+https://github.com/errbotio/err-calcbot.git
```

Errbot will automatically discover the plugin via the `errbot.plugins` entry point.


Usage
-----

Execute `!help CalcBot` to get an overview of available commands.

### Examples

```text
!calc 5+2
!calc 2x²-x-1=0
!calc x²+x+1=5
!calc 5 in² = x cm²
```


Testing & Development
---------------------

Requires Python 3.12 or newer.

1. Create a virtual environment and install the plugin with development dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install ".[dev]"
   ```

2. Run the test suite:

   ```bash
   pytest -v
   ```

3. Run linting, import sorting, and formatting checks (or install the git pre-commit hook):

   ```bash
   ruff check .
   ruff format --check .
   ```

   To run checks automatically before every commit:

   ```bash
   pre-commit install
   pre-commit run --all-files
   ```
