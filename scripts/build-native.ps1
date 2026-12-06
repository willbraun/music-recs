# Builds the two native inference pieces for Windows x64: the MOSS scoring library (native/moss) and llama-cpp-python.
# Run from a Visual Studio developer shell with the venv's Python as -Python. A GPU build needs the Vulkan SDK
# (the VULKAN_SDK variable). Pass -Cpu for a build without Vulkan, which only runs with MUSIC_RECS_ALLOW_CPU=1.
param(
    [string]$Python = ".venv\Scripts\python.exe",
    [string]$LlamaCppPythonVersion = "0.3.38",
    [switch]$Cpu
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

if (-not $Cpu -and -not $env:VULKAN_SDK) {
    throw "Install the Vulkan SDK (https://vulkan.lunarg.com) and make sure VULKAN_SDK is set, or pass -Cpu."
}
$Vulkan = if ($Cpu) { "OFF" } else { "ON" }

# MSVC cannot use GGML_NATIVE, so the instruction sets are named; the static runtime needs no VC++ redistributable.
$GgmlFlags = @("-DGGML_NATIVE=OFF", "-DGGML_AVX2=ON", "-DGGML_FMA=ON", "-DGGML_F16C=ON", "-DGGML_OPENMP=OFF", "-DGGML_VULKAN=$Vulkan")

$MossBuild = Join-Path $Root "native\moss\build"
cmake -S (Join-Path $Root "native\moss") -B $MossBuild -G Ninja -DCMAKE_BUILD_TYPE=Release `
    -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded @GgmlFlags
if ($LASTEXITCODE -ne 0) { throw "Configuring the MOSS library failed" }
cmake --build $MossBuild
if ($LASTEXITCODE -ne 0) { throw "Building the MOSS library failed" }

# llama-cpp-python compiles llama.cpp itself, so the build flags go in through CMAKE_ARGS.
# The wheel is kept in native\wheels so CI can cache it and install it without compiling again.
$env:CMAKE_ARGS = $GgmlFlags -join " "
$env:FORCE_CMAKE = "1"
$Wheels = Join-Path $Root "native\wheels"
Remove-Item -Recurse -Force $Wheels -ErrorAction SilentlyContinue
& $Python -m pip wheel "llama-cpp-python==$LlamaCppPythonVersion" --no-binary llama-cpp-python --no-deps --no-cache-dir --wheel-dir $Wheels
if ($LASTEXITCODE -ne 0) { throw "Building llama-cpp-python failed" }
& $Python -m pip install --force-reinstall --no-deps (Get-ChildItem $Wheels -Filter "llama_cpp_python-*.whl").FullName
if ($LASTEXITCODE -ne 0) { throw "Installing llama-cpp-python failed" }
