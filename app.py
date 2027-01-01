"""Root entrypoint to run the unified CropCure AI frontend and backend."""

from backend.app import app, init_model


if __name__ == "__main__":
    print("\nStarting CropCure AI (Frontend + Backend) at http://127.0.0.1:5000 ...")
    init_model()
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
    )

