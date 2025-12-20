"""Start the API simulator and open the UI in the default browser.

Usage (PowerShell):
  .\.venv\Scripts\Activate.ps1
  python run_ui.py

This starts uvicorn programmatically and opens http://127.0.0.1:8000/ui in your browser.
"""
import threading
import time
import webbrowser

import uvicorn


def _open_browser_when_ready(url: str, delay: float = 0.8):
    time.sleep(delay)
    try:
        webbrowser.open(url)
    except Exception:
        print(f"Open your browser to {url}")


if __name__ == "__main__":
    url = "http://127.0.0.1:8000/ui"
    print(f"Starting server and opening UI at {url}...")
    t = threading.Thread(target=_open_browser_when_ready, args=(url,), daemon=True)
    t.start()

    # Start uvicorn programmatically
    uvicorn.run("api_simulator:app", host="127.0.0.1", port=8000, reload=True)
