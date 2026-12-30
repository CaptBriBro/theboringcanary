# Swiss Canary full-site demo

Open `index.html` in a browser. This is a standalone interactive prototype with simulated data only. It never connects a wallet, spends funds or calls an AI provider. Messages are not encrypted; do not enter sensitive information. Navigate Home, Wall, Studio, Inbox, Admin, History, Artwork and Safety. Admin and Inbox include subsections; the old design alternatives remain in a collapsed archive. To test: `python -m pytest -q demo/test_demo.py` from repository root with Python Playwright and Chromium installed.
