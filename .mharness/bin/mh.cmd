@echo off
rem mharness CLI for Windows (CMD and PowerShell): .mharness\bin\mh.cmd <command> [args]
rem Same as: uv run --quiet --script .mharness/bin/mh <command> [args]
uv run --quiet --script "%~dp0mh" %*
