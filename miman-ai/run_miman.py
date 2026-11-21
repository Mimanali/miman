"""Start MIMAN AI.   python run_miman.py          (window)
                    python run_miman.py doctor   (environment report)"""
import sys

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "doctor":
        from miman_ai.doctor import main
    else:
        from miman_ai.ui.main_window import main
    main()
