# PyInstaller spec - build with build_exe.bat (on Windows).
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = collect_data_files("rapidocr_onnxruntime") + collect_data_files("ezdxf")
hidden = collect_submodules("rapidocr_onnxruntime") + ["openpyxl", "fpdf", "docx", "psutil", "pymupdf"]

a = Analysis(["run_miman.py"], pathex=["."], datas=datas, hiddenimports=hidden, excludes=["tkinter", "matplotlib"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="MIMAN_AI", console=False,
          icon="miman_ai/ui/miman.ico" if __import__("os").path.exists("miman_ai/ui/miman.ico") else None)
coll = COLLECT(exe, a.binaries, a.datas, name="MIMAN_AI")
