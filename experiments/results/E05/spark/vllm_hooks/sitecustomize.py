"""Loaded by E05's vLLM servers only (run_e05.sh puts this folder on their PYTHONPATH), 6 Dec.

The servers hang now and then: an engine stops producing tokens with requests running and logs nothing. ptrace is
limited to descendants on the Sparks, so py-spy cannot read a hung engine. Instead, SIGUSR1 makes any of the server's
Python processes (API server, engine core) print every thread's stack to stderr, which is the server's log. The
watchdog (e05_watchdog.py) sends it to a hung server before killing it.
"""
import faulthandler
import signal

faulthandler.register(signal.SIGUSR1, all_threads=True)
