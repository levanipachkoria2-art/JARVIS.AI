JARVIS Live Updates bootstrap

1. Copy github_updater.py to D:\JARVIS AI\
2. Replace RUN_JARVIS.bat in D:\JARVIS AI\ with the one in this package.
3. Close JARVIS once, then launch the updated RUN_JARVIS.bat.
4. Keep the PC connected to the internet.

The updater checks the public GitHub branch every 60 seconds and downloads only
trusted plugin files named remote_*.py into D:\JARVIS AI\plugins.
JARVIS's built-in plugin watcher loads changes about once per second.

This does not hot-reload the core application. Core changes may still require restart.
Do not place secrets or private data in the public repository.
