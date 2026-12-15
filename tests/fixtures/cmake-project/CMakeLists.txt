# Minimal project used by CI to exercise the reusable cmake-ci and build-test workflows.
cmake_minimum_required(VERSION 3.20)
project(fixture VERSION 0.1.0 LANGUAGES CXX)

enable_testing()
add_executable(fixture main.cpp)
add_test(NAME runs COMMAND fixture)
