# PyInstaller spec; build from api/ with `pyinstaller music-recs-api.spec` after `npm run build` in frontend/.
import os
import sys

from PyInstaller.utils.hooks import collect_all, collect_submodules, get_package_paths

IS_WINDOWS = sys.platform == "win32"

datas = [("migrations", "migrations"), ("../frontend/build", "frontend")]
binaries = []
hiddenimports = ["uvicorn.logging", "uvicorn.loops.auto", "uvicorn.protocols.http.auto", "uvicorn.lifespan.on"]

# These load native libraries, model code, or plugins dynamically, so static analysis misses them.
# Each platform bundles only its own inference stack (see requirements.txt).
if IS_WINDOWS:
    dynamic_packages = ("llama_cpp", "imageio_ffmpeg", "huggingface_hub")
else:
    dynamic_packages = ("mlx", "mlx_audio", "mlx_lm", "imageio_ffmpeg", "huggingface_hub", "transformers", "tokenizers")
for package in dynamic_packages:
    package_datas, package_binaries, package_hiddenimports = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hiddenimports

if IS_WINDOWS:
    # api.py loads the MOSS library by path (paths.get_moss_library_path), so it is data, not an import.
    moss_library = os.path.abspath(os.path.join("..", "native", "moss", "build", "moss_scorer.dll"))
    if not os.path.isfile(moss_library):
        raise SystemExit(f"Build the MOSS library first (scripts/build-native.ps1): {moss_library} not found")
    binaries.append((moss_library, "moss"))
    # llama.cpp's DLLs link the C++ runtime dynamically, and PyInstaller does not bundle msvcp140 by itself.
    system_directory = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    for runtime_dll in ("msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        runtime_path = os.path.join(system_directory, runtime_dll)
        if os.path.isfile(runtime_path):
            binaries.append((runtime_path, "."))
    # The Vulkan libraries import vulkan-1.dll, which a PC without a GPU driver lacks; bundled, the app reports "no GPU" instead of failing to load.
    vulkan_loader = os.path.join(os.environ.get("VULKAN_SDK", ""), "Bin", "vulkan-1.dll")
    if os.path.isfile(vulkan_loader):
        binaries.append((vulkan_loader, "."))
else:
    # C++ headers and CMake files are only for building MLX extensions.
    datas = [(src, dest) for src, dest in datas if not dest.startswith(("mlx/include", "mlx/share", "mlx/lib/cmake"))]

    # Tauri copies bundle resources without symlinks, so the app loads the root libmlx.dylib and MLX looks for the metallib beside it.
    datas = [(src, dest) for src, dest in datas if os.path.basename(src) != "mlx.metallib"]
    datas.append((os.path.join(get_package_paths("mlx")[1], "lib", "mlx.metallib"), "."))

# yt-dlp imports its extractors by name.
hiddenimports += collect_submodules("yt_dlp")

# Unused by the app, but transformers and mlx-audio probe for them and PyInstaller bundles whatever is installed.
excludes = [
    "torch", "torchaudio", "torchvision", "torchgen", "functorch", "accelerate",
    "numba", "llvmlite", "librosa", "sklearn", "matplotlib", "pandas", "IPython", "pytest", "tkinter",
    "muq", "laya", "x_clip", "nnaudio",
]

analysis = Analysis(["api.py"], datas=datas, binaries=binaries, hiddenimports=hiddenimports, excludes=excludes)
pyz = PYZ(analysis.pure)

# onedir: a onefile build would re-extract the large inference stack on every launch.
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name="music-recs-api", console=True)
coll = COLLECT(exe, analysis.binaries, analysis.datas, name="music-recs-api")
