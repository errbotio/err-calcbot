import os
import shutil
import subprocess

from errbot import BotPlugin, botcmd

DEFAULT_QALC_PATH = "/usr/bin/qalc"
QALC_TIMEOUT = 10


def resolve_qalc_path() -> str | None:
    """Resolve the path to the `qalc` executable."""
    configured = os.environ.get("QALC_PATH", "").strip()
    if configured:
        if os.path.isfile(configured):
            return configured
        return shutil.which(configured)
    return shutil.which("qalc") or (DEFAULT_QALC_PATH if os.path.isfile(DEFAULT_QALC_PATH) else None)


class CalcBot(BotPlugin):
    """Smart calculator, unit converter, and math solver powered by qalc."""

    @botcmd
    def calc(self, msg, args: str) -> str:
        """Calculate, solve, or convert the given expression.

        Examples:
            !calc 5+2
            !calc x²+x+1=5
            !calc 5 in² = x cm²
        """
        expression = args.strip()
        if not expression:
            return "Please give me an expression to solve."

        qalc_path = resolve_qalc_path()
        if not qalc_path:
            return (
                "ERROR: this plugin requires libqalculate with the `qalc` command to be installed. "
                "To customize the `qalc` path, set the environment variable QALC_PATH "
                f"(default: {DEFAULT_QALC_PATH})."
            )

        try:
            result = subprocess.run(
                [qalc_path, "-t", expression],
                capture_output=True,
                text=True,
                timeout=QALC_TIMEOUT,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return "ERROR: calculation timed out."
        except OSError as exc:
            return f"ERROR: failed to run qalc: {exc}"

        output = result.stdout.strip()
        if output:
            return output
        error_output = result.stderr.strip()
        if error_output:
            return f"ERROR: {error_output}"
        if result.returncode != 0:
            return f"ERROR: qalc exited with status {result.returncode}."
        return "No result returned."
