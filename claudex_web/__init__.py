"""ClaudeX Studio - the full-stack web edition of ClaudeX.

The CLI edition (`python -m claudex`) and this web edition share one engine:
every action the browser starts is a real `claudex` command, parsed by the
CLI's own argument parser and run by the CLI's own command functions. Only the
console is swapped, so output becomes a live event stream instead of terminal
text. Standard library only, like the rest of ClaudeX.
"""

__version__ = "0.1.0"
EDITION = "web"
