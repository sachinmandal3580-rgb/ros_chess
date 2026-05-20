cmake_minimum_required(VERSION 3.8)
project(ros_chess)

# Default to C++17 (Standard for ROS 2 Jazzy)
if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
endif()
if(COMPILER_COMPATIBLE_GNUCXX)
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# =====================================================================
# 1. FIND DEPENDENCIES
# =====================================================================
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)

# Uncomment this if you are generating custom messages/services/actions
# find_package(rosidl_default_generators REQUIRED)

# =====================================================================
# 2. DECLARE CUSTOM MESSAGES / SERVICES / ACTIONS
#    (Replaces add_service_files and generate_messages)
# =====================================================================
# if(rosidl_default_generators_FOUND)
#   rosidl_generate_interfaces(${PROJECT_NAME}
#     "srv/YourCustomService.srv"
#     DEPENDENCIES std_msgs
#   )
# endif()

# =====================================================================
# 3. BUILD C++ EXECUTABLES
#    (Replaces add_executable and target_link_libraries)
# =====================================================================
# add_executable(ros_chess_node src/ros_chess_node.cpp)
# target_include_directories(ros_chess_node PUBLIC
#   $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
#   $<INSTALL_INTERFACE:include>
# )
# ament_target_dependencies(ros_chess_node rclcpp std_msgs)

# If your node depends on your custom generated services, link it here:
# rosidl_get_typesupport_target(cpp_typesupport_target "${PROJECT_NAME}" "rosidl_typesupport_cpp")
# target_link_libraries(ros_chess_node "${cpp_typesupport_target}")

# =====================================================================
# 4. INSTALL ASSETS (URDF, Launch, Configurations)
#    CRITICAL: This is what copies your folders to the install directory!
# =====================================================================
install(DIRECTORY
  urdf
  launch
  gazebo_models
  rviz
  DESTINATION share/${PROJECT_NAME}
)

# Install C++ executables to the lib directory if you uncommented section 3
# install(TARGETS ros_chess_node
#   DESTINATION lib/${PROJECT_NAME}
# )

# =====================================================================
# 5. AMENT PACKAGE MACRO (Must be at the absolute end)
#    (Replaces catkin_package)
# =====================================================================
ament_package()