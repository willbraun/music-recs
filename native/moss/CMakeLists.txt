cmake_minimum_required(VERSION 3.21)
project(moss_scorer LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
# ggml is linked statically so the result is one library with no ggml DLLs beside it.
set(BUILD_SHARED_LIBS OFF)

# Only the CPU and Vulkan backends are vendored (see THIRD_PARTY.md); a GPU build passes -DGGML_VULKAN=ON.
foreach(backend BLAS CANN CUDA HIP METAL MUSA OPENCL OPENVINO RPC SYCL WEBGPU ZDNN ZENDNN)
    set(GGML_${backend} OFF CACHE BOOL "Not vendored" FORCE)
endforeach()
set(GGML_BACKEND_DL OFF CACHE BOOL "Backends are linked in" FORCE)

if(MSVC)
    add_compile_definitions(_CRT_SECURE_NO_WARNINGS NOMINMAX WIN32_LEAN_AND_MEAN)
endif()

find_package(Threads REQUIRED)
add_subdirectory(third_party/ggml ggml)

add_library(yyjson STATIC third_party/yyjson/yyjson.c)
target_include_directories(yyjson PUBLIC third_party/yyjson)

add_library(moss_scorer SHARED moss_scorer.cpp)
target_include_directories(moss_scorer PRIVATE third_party/hot-step)
target_include_directories(moss_scorer SYSTEM PRIVATE third_party/ggml/include)
target_link_libraries(moss_scorer PRIVATE yyjson ggml Threads::Threads ${CMAKE_DL_LIBS})
if(TARGET ggml-base)
    target_link_libraries(moss_scorer PRIVATE ggml-base)
endif()
foreach(backend cpu vulkan)
    if(TARGET ggml-${backend})
        target_link_libraries(moss_scorer PRIVATE ggml-${backend})
    endif()
endforeach()
set_target_properties(moss_scorer PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}"
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
