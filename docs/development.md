# Development

Python 3.10 or newer is required. The policy generator and app core use the standard library. The optional GUI dependency is PySide6.

Run the tests from the repository root:

```sh
python -m pytest
```

The GUI smoke test uses `QT_QPA_PLATFORM=offscreen`. Scanner tests use small fixtures; they do not scan the installed mod library. The master outputs are versioned data, not test-generated files.

Keep app validation and file generation in `app/core.py`; `app/main.py` should only collect fields, display errors, and call the core. Add a test for each new validation or output behavior.
