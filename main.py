import os
import sys

def main():
    """Main application entry point. Bootstraps paths, settings, logging, and boots GUI."""
    print("Initializing AI Meeting Assistant...")
    
    # 1. Verify python environment matches project requirements
    if sys.version_info < (3, 10):
        print("CRITICAL ERROR: AI Meeting Assistant requires Python 3.10 or higher.")
        print(f"Current Python version: {sys.version}")
        sys.exit(1)
        
    try:
        # Import settings to trigger directory checkout and env loading
        from app.config import settings
        logger = settings.setup_logger("main", settings.LOG_LEVEL)
        logger.info("Application bootstrap started.")
        
        # 2. Launch Main CustomTkinter Window
        logger.info("Launching CustomTkinter GUI mainloop...")
        from app.ui.main_window import MainWindow
        app = MainWindow()
        app.mainloop()
        
        logger.info("Application shut down cleanly.")
        
    except ImportError as e:
        print(f"\nCRITICAL IMPORT ERROR: {e}")
        print("Please verify that all dependencies are installed inside the virtual environment:")
        print("  1. Activate venv: .\\venv\\Scripts\\activate")
        print("  2. Install: pip install -r requirements.txt\n")
        sys.exit(1)
    except Exception as e:
        print(f"CRITICAL CRASH ON STARTUP: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
