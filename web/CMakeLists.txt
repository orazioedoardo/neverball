# Neverball for the web, with Emscripten:
#
#     emcmake cmake -S web -B build
#     cmake --build build
#
# writes Neverball.js, Neverball.wasm and Neverball.data, to be run by a web page, and Neverball.png, a 256x256 icon.
# The page starts the game (callMain), and keeps its saves (/neverball: settings, scores, replays) in IndexedDB.
#
# This differs from Neverball's own web build (emscripten/ball.mk, for its site's page in js/):
# - the sound is the desktop's (share/audio.c: SDL's audio and libvorbis), not the page's Web Audio
# - the data has every level set, ball and course, with the maps compiled (web/prepare.py), instead of downloading
#   packages from Neverball's site when they're picked (share/fetch_null.c, as a desktop build without curl)
# - the few functions the game calls on the page are in web/neverball.js
# - the translations are in (po/, compiled to the data's locale folder by prepare.py): the game is in the language
#   picked in its options, or else the browser's
#
# Needs Python (prepare.py) with Pillow (icon.py), msgfmt (gettext) for the translations, and Node, which the emsdk
# has, to run mapc, the map compiler, built here for it. gl4es (web/gl4es, a submodule) translates the game's OpenGL to
# WebGL.

cmake_minimum_required(VERSION 3.20)
project(Neverball C)

if(NOT EMSCRIPTEN)
	message(FATAL_ERROR "This is the web build, configured with emcmake: build the game for the desktop with make")
endif()

set(SRC "${CMAKE_CURRENT_SOURCE_DIR}/..")   # the game's repository
set(CMAKE_C_STANDARD 99)
set(CMAKE_C_EXTENSIONS ON)   # gnu99, as Neverball's web build
if(NOT CMAKE_BUILD_TYPE)
	set(CMAKE_BUILD_TYPE Release)
endif()

# The version, as scripts/version.sh makes it (git describe, or neverball-version.txt), in the build folder
execute_process(COMMAND git describe --tags --first-parent --match "neverball-*"
                WORKING_DIRECTORY "${SRC}" OUTPUT_VARIABLE VERSION OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
if(VERSION)
	string(REGEX REPLACE "^neverball-" "" VERSION "${VERSION}")
	string(REGEX REPLACE "-[0-9]+-g(.*)$" " (\\1)" VERSION "${VERSION}")
else()
	file(STRINGS "${SRC}/neverball-version.txt" VERSION LIMIT_COUNT 1)
endif()
string(REPLACE "\"" "" VERSION "${VERSION}")
file(CONFIGURE OUTPUT "${CMAKE_BINARY_DIR}/generated/version.h" CONTENT
     "#ifndef VERSION_H\n#define VERSION_H 1\n#define VERSION \"@VERSION@\"\n#endif\n" @ONLY)

# gl4es, which always builds into its own source tree
include(ExternalProject)
set(GL4ES_DIR "${CMAKE_CURRENT_SOURCE_DIR}/gl4es")
set(GL4ES_LIBRARY "${GL4ES_DIR}/lib/libGL.a")
ExternalProject_Add(gl4es
	SOURCE_DIR "${GL4ES_DIR}"
	CMAKE_ARGS
		-DCMAKE_TOOLCHAIN_FILE=${CMAKE_TOOLCHAIN_FILE}
		-DCMAKE_BUILD_TYPE=Release
		-DNOX11=ON
		-DNOEGL=ON
		-DSTATICLIB=ON
	INSTALL_COMMAND ""
	BUILD_BYPRODUCTS "${GL4ES_LIBRARY}")

set(PORTS -sUSE_SDL=2 -sUSE_SDL_TTF=2 -sUSE_LIBPNG=1 -sUSE_LIBJPEG=1)

# mapc, the map compiler, run by Node to compile the maps for the data
add_executable(mapc
	${SRC}/share/mapclib.c ${SRC}/share/mapc.c ${SRC}/share/array.c ${SRC}/share/base_config.c
	${SRC}/share/base_image.c ${SRC}/share/binary.c ${SRC}/share/common.c ${SRC}/share/dir.c ${SRC}/share/fs_common.c
	${SRC}/share/fs_jpg.c ${SRC}/share/fs_png.c ${SRC}/share/fs_stdio.c ${SRC}/share/miniz.c ${SRC}/share/list.c
	${SRC}/share/log.c ${SRC}/share/queue.c ${SRC}/share/solid_base.c ${SRC}/share/vec3.c)
target_include_directories(mapc PRIVATE "${SRC}/share")
target_compile_definitions(mapc PRIVATE NDEBUG)
target_compile_options(mapc PRIVATE ${PORTS})
target_link_options(mapc PRIVATE ${PORTS} -sALLOW_MEMORY_GROWTH=1 -sNODERAWFS=1 -sENVIRONMENT=node)
# Apart from the game's files
set_target_properties(mapc PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/tools")

# The data, in files/data: the game's data folder with its maps compiled, without the maps' and images' sources
find_package(Python3 REQUIRED COMPONENTS Interpreter)
set(FILES "${CMAKE_BINARY_DIR}/files")
add_custom_target(neverball_data
	COMMAND Python3::Interpreter "${CMAKE_CURRENT_SOURCE_DIR}/prepare.py" "${SRC}/data" "${FILES}/data" --po "${SRC}/po"
	        --mapc "$<TARGET_FILE:mapc>" --node "${CMAKE_CROSSCOMPILING_EMULATOR}" --cache "${CMAKE_BINARY_DIR}/sols"
	BYPRODUCTS "${FILES}/data/.stamp"
	DEPENDS mapc
	VERBATIM)

# The game: the sources of Neverball's web build, with the desktop's sound and no package downloads
add_executable(Neverball
	${SRC}/ball/demo.c ${SRC}/ball/demo_dir.c ${SRC}/ball/game_client.c ${SRC}/ball/game_common.c
	${SRC}/ball/game_draw.c ${SRC}/ball/game_proxy.c ${SRC}/ball/game_server.c ${SRC}/ball/hud.c ${SRC}/ball/level.c
	${SRC}/ball/main.c ${SRC}/ball/progress.c ${SRC}/ball/score.c ${SRC}/ball/set.c ${SRC}/ball/st_ball.c
	${SRC}/ball/st_conf.c ${SRC}/ball/st_demo.c ${SRC}/ball/st_done.c ${SRC}/ball/st_fail.c ${SRC}/ball/st_goal.c
	${SRC}/ball/st_help.c ${SRC}/ball/st_level.c ${SRC}/ball/st_name.c ${SRC}/ball/st_over.c ${SRC}/ball/st_pause.c
	${SRC}/ball/st_play.c ${SRC}/ball/st_save.c ${SRC}/ball/st_set.c ${SRC}/ball/st_shared.c ${SRC}/ball/st_start.c
	${SRC}/ball/st_title.c ${SRC}/ball/st_game_link.c ${SRC}/ball/util.c
	${SRC}/putt/hud.c ${SRC}/putt/game.c ${SRC}/putt/hole.c ${SRC}/putt/course.c ${SRC}/putt/st_all.c
	${SRC}/share/array.c ${SRC}/share/audio.c ${SRC}/share/ball.c ${SRC}/share/base_config.c
	${SRC}/share/base_image.c ${SRC}/share/binary.c ${SRC}/share/cmd.c ${SRC}/share/common.c ${SRC}/share/config.c
	${SRC}/share/dir.c ${SRC}/share/fbo.c ${SRC}/share/fetch_null.c ${SRC}/share/font.c ${SRC}/share/fs_common.c
	${SRC}/share/fs_jpg.c ${SRC}/share/fs_ov.c ${SRC}/share/fs_png.c ${SRC}/share/fs_stdio.c ${SRC}/share/miniz.c
	${SRC}/share/geom.c ${SRC}/share/glext.c ${SRC}/share/ease.c ${SRC}/share/transition.c ${SRC}/share/gui.c
	${SRC}/share/hmd_null.c ${SRC}/share/image.c ${SRC}/share/joy.c ${SRC}/share/lang.c ${SRC}/share/list.c
	${SRC}/share/log.c ${SRC}/share/mtrl.c ${SRC}/share/package.c ${SRC}/share/part.c ${SRC}/share/queue.c
	${SRC}/share/solid_all.c ${SRC}/share/solid_base.c ${SRC}/share/solid_draw.c ${SRC}/share/solid_sim_sol.c
	${SRC}/share/solid_vary.c ${SRC}/share/st_common.c ${SRC}/share/st_package.c ${SRC}/share/mapclib.c
	${SRC}/share/state.c ${SRC}/share/text.c ${SRC}/share/theme.c ${SRC}/share/tilt_null.c ${SRC}/share/vec3.c
	${SRC}/share/video.c)
target_include_directories(Neverball PRIVATE "${CMAKE_BINARY_DIR}/generated" "${SRC}/share" "${GL4ES_DIR}/include")
# ENABLE_FETCH=0: no package downloads, as a desktop build without curl; ENABLE_NLS: the translations, from the data
target_compile_definitions(Neverball PRIVATE NDEBUG ENABLE_FETCH=0 ENABLE_NLS=1 CONFIG_LOCALE="/data/locale")
set(GAME_PORTS ${PORTS} -sUSE_OGG=1 -sUSE_VORBIS=1)
target_compile_options(Neverball PRIVATE ${GAME_PORTS})
add_dependencies(Neverball gl4es neverball_data)
target_link_libraries(Neverball PRIVATE "${GL4ES_LIBRARY}")
set_target_properties(Neverball PROPERTIES SUFFIX ".js")
target_link_options(Neverball PRIVATE
	${GAME_PORTS}
	-sALLOW_MEMORY_GROWTH=1
	-sFULL_ES2=1
	-sINVOKE_RUN=0
	-sEXPORTED_FUNCTIONS=_main,_push_user_event
	-sEXPORTED_RUNTIME_METHODS=callMain,FS,IDBFS,addRunDependency,removeRunDependency
	-lidbfs.js
	"--pre-js=${CMAKE_CURRENT_SOURCE_DIR}/neverball.js"
	"--preload-file=${FILES}/data@/data")
# Relink when the data or the page functions change
set_property(TARGET Neverball APPEND PROPERTY LINK_DEPENDS
             "${FILES}/data/.stamp" "${CMAKE_CURRENT_SOURCE_DIR}/neverball.js")

# The icon: Neverball's own, 256x256, with the ball a little smaller (icon.py)
add_custom_command(
	OUTPUT "${CMAKE_BINARY_DIR}/Neverball.png"
	COMMAND Python3::Interpreter "${CMAKE_CURRENT_SOURCE_DIR}/icon.py" "${SRC}/js/icon_256.png"
	        "${CMAKE_BINARY_DIR}/Neverball.png"
	DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/icon.py" "${SRC}/js/icon_256.png"
	VERBATIM)
add_custom_target(neverball_icon ALL DEPENDS "${CMAKE_BINARY_DIR}/Neverball.png")
