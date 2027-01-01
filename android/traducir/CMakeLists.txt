# libpapiro_traducir.so: CTranslate2 and SentencePiece in one library that asks
# for nothing but Android's own (see compilar.sh). Also builds on a computer,
# where the tests use it.
cmake_minimum_required(VERSION 3.24)
project(papiro_traducir CXX C)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
set(CMAKE_POLICY_VERSION_MINIMUM 3.5)

set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(BUILD_CLI OFF CACHE BOOL "" FORCE)
set(WITH_MKL OFF CACHE BOOL "" FORCE)
set(WITH_RUY ON CACHE BOOL "" FORCE)  # Google's, made for phones
set(OPENMP_RUNTIME COMP CACHE STRING "" FORCE)
set(SPM_ENABLE_SHARED OFF CACHE BOOL "" FORCE)
set(SPM_ENABLE_TCMALLOC OFF CACHE BOOL "" FORCE)
if(ANDROID)
  foreach(language C CXX)
    set(OpenMP_${language}_FLAGS "-fopenmp -static-openmp" CACHE STRING "" FORCE)
    set(OpenMP_${language}_LIB_NAMES "" CACHE STRING "" FORCE)
  endforeach()
endif()

add_subdirectory(${CTRANSLATE2} ctranslate2 EXCLUDE_FROM_ALL)
add_subdirectory(${SENTENCEPIECE} sentencepiece EXCLUDE_FROM_ALL)

# (CTranslate2 forgets it when it is not a shared library itself.)
set_target_properties(ctranslate2 PROPERTIES POSITION_INDEPENDENT_CODE ON)

add_library(papiro_traducir SHARED papiro_traducir.cc)
target_include_directories(papiro_traducir PRIVATE ${SENTENCEPIECE}/src)
target_link_libraries(papiro_traducir PRIVATE ctranslate2 sentencepiece-static)
target_link_options(papiro_traducir PRIVATE -Wl,--exclude-libs,ALL -Wl,--gc-sections -Wl,-s -Wl,--no-undefined)
if(ANDROID)
  target_link_options(papiro_traducir PRIVATE -fopenmp -static-openmp -Wl,-z,max-page-size=16384)
else()
  find_package(OpenMP REQUIRED)
  target_link_libraries(papiro_traducir PRIVATE OpenMP::OpenMP_CXX)
endif()
