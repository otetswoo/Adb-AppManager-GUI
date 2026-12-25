# Contributing to Android App Manager

## Issues

Bug reports and feature ideas are welcome in the [issues](https://github.com/otetswoo/Adb-AppManager-GUI/issues). Please include:

- distribution and version (ALT Linux, Debian, Ubuntu, …);
- Python version, PyQt5 version, `adb version` and `scrcpy --version` (if mirroring is involved);
- the connected device model and Android version;
- exact steps to reproduce and the full error text.

Do not paste private data: device serials, IP addresses, account names or photos from the screen.

## Pull requests

1. Fork the repository and create a topic branch from `main`.
2. Keep changes focused: one fix or feature per pull request.
3. Follow the existing code style: Python 3.10+, type hints where they clarify the code, docstrings for public functions and classes.
4. UI text must be added to both languages in `src/android_manager/utils/i18n.py`.
5. Run the checks locally before opening a pull request:

```sh
python3 -m pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -v
flake8 src/ --max-line-length=100
black --check src/
```

6. Describe in the pull request what changed and how it was checked (commands, devices, screenshots if the UI changed).

## Code conventions

- UI code lives in `src/android_manager/ui/`, ADB and scrcpy logic in `src/android_manager/core/`, pure parsers in `core/adb_parser.py`, shared helpers in `utils/`.
- Long-running commands must not block the GUI thread: use `AdbWorker` / `AdbBatchWorker` / `ScrcpySession`.
- Validate package names, device IDs, APK paths and Wi-Fi addresses with `utils/validators.py`.
- Do not add hard-coded absolute paths or distribution-specific commands.

## License

By contributing, you agree that your changes are distributed under the project's MIT License (see `LICENSE`).
