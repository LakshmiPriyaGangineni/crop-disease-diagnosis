"""Root entrypoint to run the unified CropCure AI frontend and backend."""

import sys
from pathlib import Path

from backend.app import app, init_model
from backend.suppliers import configure_quick_start


def launch_browser():
    """Bind before opening the browser so a stale server cannot handle login."""
    import webbrowser
    from werkzeug.serving import make_server

    configure_quick_start(Path(__file__).with_name(".env"))
    with make_server("127.0.0.1", 5000, app, threaded=True) as server:
        url = "http://localhost:5000/"
        print(f"CropCure AI is running at {url}. Press Ctrl+C to stop.", flush=True)
        webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__" and "--open-browser" in sys.argv:
    launch_browser()
elif __name__ == "__main__":
    print("\nStarting CropCure AI at http://localhost:5000 ...")
    init_model()
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
    )

