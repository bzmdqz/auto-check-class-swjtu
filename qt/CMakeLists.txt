cmake_minimum_required(VERSION 3.21)
project(AutoClassQt VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(NOT DEFINED CMAKE_PREFIX_PATH)
    set(CMAKE_PREFIX_PATH "D:/Software/QT/6.11.1/mingw_64")
endif()

find_package(Qt6 6.8 REQUIRED COMPONENTS Widgets Network)
qt_standard_project_setup(REQUIRES 6.8)
set(CMAKE_AUTORCC ON)

qt_add_executable(AutoClassQt WIN32 main.cpp backend.qrc)
target_link_libraries(AutoClassQt PRIVATE Qt6::Widgets Qt6::Network)
set_target_properties(AutoClassQt PROPERTIES WIN32_EXECUTABLE TRUE)

install(TARGETS AutoClassQt RUNTIME DESTINATION .)
