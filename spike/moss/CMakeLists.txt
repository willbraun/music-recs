cmake_minimum_required(VERSION 3.21)
project(moss_scorer LANGUAGES C CXX)

# Path to HOT-Step CPP's engine/ directory (pinned commit, submodule engine/ggml initialised).
set(HOT_STEP_ENGINE "" CACHE PATH "HOT-Step CPP engine directory")
if(NOT EXISTS "${HOT_STEP_ENGINE}/ggml/include/ggml.h")
    message(FATAL_ERROR "Set -DHOT_STEP_ENGINE=<HOT-Step-CPP>/engine and init its engine/ggml submodule")
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
# ggml is linked statically so the result is one library with no ggml DLLs beside it.
set(BUILD_SHARED_LIBS OFF)

if(MSVC)
    add_compile_definitions(_CRT_SECURE_NO_WARNINGS NOMINMAX WIN32_LEAN_AND_MEAN)
endif()

find_package(Threads REQUIRED)
add_subdirectory("${HOT_STEP_ENGINE}/ggml" ggml)

add_library(yyjson STATIC "${HOT_STEP_ENGINE}/vendor/yyjson/yyjson.c")
target_include_directories(yyjson PUBLIC "${HOT_STEP_ENGINE}/vendor/yyjson")

add_library(moss_scorer SHARED moss_scorer.cpp)
target_include_directories(moss_scorer PRIVATE "${HOT_STEP_ENGINE}/src" "${HOT_STEP_ENGINE}")
target_include_directories(moss_scorer SYSTEM PRIVATE "${HOT_STEP_ENGINE}/ggml/include")
target_link_libraries(moss_scorer PRIVATE yyjson ggml Threads::Threads ${CMAKE_DL_LIBS})
if(TARGET ggml-base)
    target_link_libraries(moss_scorer PRIVATE ggml-base)
endif()
foreach(backend cpu blas cuda metal vulkan)
    if(TARGET ggml-${backend})
        target_link_libraries(moss_scorer PRIVATE ggml-${backend})
    endif()
endforeach()
set_target_properties(moss_scorer PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}"
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
