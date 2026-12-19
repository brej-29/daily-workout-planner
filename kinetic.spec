# PyInstaller spec for the Kinetic desktop app.
#   pip install -r requirements.txt -r requirements-desktop.txt
#   pyinstaller kinetic.spec --noconfirm
# Output: dist/Kinetic/Kinetic(.exe)
# -*- mode: python ; coding: utf-8 -*-
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

datas = [
    ("app.py", "."),
    ("kinetic", "kinetic"),
    ("data", "data"),
    ("static", "static"),
    (".streamlit/config.toml", ".streamlit"),
]
datas += collect_data_files("streamlit")
datas += collect_data_files("altair")
for pkg in ("streamlit", "openai", "altair", "pandas", "numpy", "pyarrow", "platformdirs", "httpx", "pydantic"):
    try:
        datas += copy_metadata(pkg)
    except Exception:
        pass

hiddenimports = (
    collect_submodules("streamlit")
    + collect_submodules("kinetic")
    + collect_submodules("openai")
    + ["platformdirs", "altair", "pandas", "sqlite3"]
)
if sys.platform == "win32":
    hiddenimports += ["webview.platforms.edgechromium", "clr"]

a = Analysis(
    ["launcher.py"],
    pathex=["."],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Kinetic",
    icon="static/icon.ico",
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Kinetic", upx=False)
app = None
if sys.platform == "darwin":
    app = BUNDLE(coll, name="Kinetic.app", icon=None, bundle_identifier="app.kinetic.coach")
