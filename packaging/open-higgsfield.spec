# PyInstaller recipe for the desktop app. Build it with packaging/build.sh (run from the repository root).
import os
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH).parent
datas = [(str(root / "web"), "web"), (str(root / "studios"), "studios"), (str(root / "oh.py"), ".")]
datas += [(str(p), "providers") for p in (root / "providers").glob("*.json")]
hidden = collect_submodules("providers") + collect_submodules("uvicorn") + collect_submodules("websockets") + ["multipart", "pypdf"]

a = Analysis([str(root / "desktop.py")], pathex=[str(root), str(root / "studios")], datas=datas,
             hiddenimports=hidden, excludes=["tkinter"])
pyz = PYZ(a.pure)
# CODESIGN_IDENTITY (a "Developer ID Application: ..." name) signs the Mac app with the hardened runtime, which Apple's
# notarization needs; without it the build is only ad-hoc signed. See packaging/sign_mac.sh.
identity = os.environ.get("CODESIGN_IDENTITY") or None
entitlements = str(root / "packaging" / "entitlements.plist") if identity else None
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Open Higgsfield", console=False,
          codesign_identity=identity, entitlements_file=entitlements)
coll = COLLECT(exe, a.binaries, a.datas, name="Open Higgsfield")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="Open Higgsfield.app", bundle_identifier="sh.videorouter.open-higgsfield",
                 codesign_identity=identity, entitlements_file=entitlements,
                 info_plist={"NSMicrophoneUsageDescription": "Open Higgsfield uses the microphone for the live voice changer.",
                             "CFBundleShortVersionString": "0.1.1"})
