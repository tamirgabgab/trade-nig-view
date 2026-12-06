"""The scanner's five daily rules (DT6, ADR 0127): built-in Python strategies, read only.

Each file follows the contract of ``strategies/README.md`` (``SPEC`` and ``signals``) and is listed
by ``app.backtest.python_loader.PythonStrategies`` beside the user's files, so the screener, the
backtester, the agents and the setup's history (DT1) read one implementation. They are long
entries only: a rule says when a symbol *matched*, never what to do; the exit is the engine's
(a stop, a target, a time stop) or the Trade plan drawing's. On closes only, as the pack's
scanner, so every rule works on any bars (they are meant for daily ones). A bar ``t`` uses bars up
to ``t``; before a rule has the bars it needs it does not fire.
"""

from __future__ import annotations

from pathlib import Path

#: The folder of the built-in files.
BUILTIN_DIR = Path(__file__).resolve().parent
