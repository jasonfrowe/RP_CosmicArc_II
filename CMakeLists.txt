cmake_minimum_required(VERSION 3.28)

include(${CMAKE_CURRENT_LIST_DIR}/tools/rp6502.cmake)

project(RP_CosmicArc_II C CXX ASM)

find_package(Python3 REQUIRED COMPONENTS Interpreter)
set(ART_PYTHON ${Python3_EXECUTABLE})

add_executable(RP_CosmicArc_II)
rp6502_align(RP_CosmicArc_II "XRAM_(?!IMG_|TILES_|MAP_|SFX_DATA|PCM|PSG|FACE$|PIC$|KEYBOARD|GAMEPAD|TXT$|HUD_|MSG$).*")

function(arc_sheet name w h xram_dest)
    set(bpp 4)
    if(ARGC GREATER 4)
        set(bpp ${ARGV4})
    endif()
    set(out ${CMAKE_CURRENT_BINARY_DIR}/${name}.bin)
    add_custom_command(
        OUTPUT ${out}
        COMMAND ${ART_PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/tools/png2bin.py
            ${CMAKE_CURRENT_SOURCE_DIR}/images/${name}.png ${out} ${w} ${h} ${bpp}
        DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/tools/png2bin.py ${CMAKE_CURRENT_SOURCE_DIR}/images/${name}.png
        VERBATIM
    )
    rp6502_asset(RP_CosmicArc_II XRAM(${xram_dest}) ${out})
endfunction()

# Sprite & tile sheets, of 4 bits a pixel but for the Ark
arc_sheet(ark          64 32 XRAM_IMG_ARK 8)
arc_sheet(rock_l       24 24 XRAM_IMG_ROCK_L)
arc_sheet(rock_m       16 16 XRAM_IMG_ROCK_M)
arc_sheet(rock_s       12 12 XRAM_IMG_ROCK_S)
arc_sheet(saucer       24 12 XRAM_IMG_SAUCER)
arc_sheet(raider       16 16 XRAM_IMG_RAIDER)
arc_sheet(gunship      24 24 XRAM_IMG_GUNSHIP)
arc_sheet(missile      12 12 XRAM_IMG_MISSILE)
arc_sheet(pod          12 12 XRAM_IMG_POD)
arc_sheet(shots         8  8 XRAM_IMG_SHOTS)
arc_sheet(boom         16 16 XRAM_IMG_BOOM)
arc_sheet(creatures    12 12 XRAM_IMG_CREATURES)
arc_sheet(cargo        12 12 XRAM_IMG_CARGO)
arc_sheet(beam         20 16 XRAM_IMG_BEAM)
arc_sheet(hold         16 20 XRAM_IMG_HOLD)
arc_sheet(gun          12  8 XRAM_IMG_GUN)
arc_sheet(pulse        32  4 XRAM_IMG_PULSE)
arc_sheet(tunnel       24 16 XRAM_IMG_TUNNEL)
arc_sheet(tiles_hud     8  8 XRAM_TILES_HUD)

# 16-color palettes loaded directly into XRAM
rp6502_asset(RP_CosmicArc_II XRAM(XRAM_PALETTES) images/palettes.bin)

# Sound effects: streams for the PSG, and samples in the order of src/gen/sfx_ids.h
rp6502_asset(RP_CosmicArc_II XRAM(XRAM_SFX_DATA) music/sfx.bin)
set(pcm)
foreach(name ark_lost ship_lost big_boom klaxon relic)
    list(APPEND pcm ${CMAKE_CURRENT_SOURCE_DIR}/music/pcm/${name}.wav)
endforeach()
add_custom_command(
    OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/pcm.bin
    COMMAND ${ART_PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/tools/mkpcm.py ${CMAKE_CURRENT_BINARY_DIR}/pcm.bin ${pcm}
    DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/tools/mkpcm.py ${pcm}
    VERBATIM
)
rp6502_asset(RP_CosmicArc_II pcm.bin ${CMAKE_CURRENT_BINARY_DIR}/pcm.bin)

# The backdrops: space and the planets (video.c)
file(GLOB backdrops CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/images/space/*.png ${CMAKE_CURRENT_SOURCE_DIR}/images/worlds/*.png)
add_custom_command(
    OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/backdrops.bin
    COMMAND ${ART_PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/tools/backdrops.py ${CMAKE_CURRENT_SOURCE_DIR}/images
        ${CMAKE_CURRENT_BINARY_DIR}/backdrops.bin
    DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/tools/backdrops.py ${CMAKE_CURRENT_SOURCE_DIR}/tools/png2bin.py ${backdrops}
    VERBATIM
)
rp6502_asset(RP_CosmicArc_II backdrops.bin ${CMAKE_CURRENT_BINARY_DIR}/backdrops.bin)

# The people at the starports: portraits and words (talk.c), and their names
file(GLOB faces CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/images/faces/*.png)
add_custom_command(
    OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/people.bin ${CMAKE_CURRENT_BINARY_DIR}/gen/people_gen.h
    COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_CURRENT_BINARY_DIR}/gen
    COMMAND ${ART_PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/tools/people.py ${CMAKE_CURRENT_SOURCE_DIR}/story/people.txt
        ${CMAKE_CURRENT_SOURCE_DIR}/images/faces ${CMAKE_CURRENT_BINARY_DIR}/people.bin
        ${CMAKE_CURRENT_BINARY_DIR}/gen/people_gen.h
    DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/tools/people.py ${CMAKE_CURRENT_SOURCE_DIR}/tools/png2bin.py
        ${CMAKE_CURRENT_SOURCE_DIR}/story/people.txt ${faces}
    VERBATIM
)
target_sources(RP_CosmicArc_II PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/gen/people_gen.h)
target_include_directories(RP_CosmicArc_II PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/gen)
rp6502_asset(RP_CosmicArc_II people.bin ${CMAKE_CURRENT_BINARY_DIR}/people.bin)

# The story: its words, and its pictures (story.c, scene.c)
file(GLOB scenes CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/images/story/*.png)
add_custom_command(
    OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/story.bin ${CMAKE_CURRENT_BINARY_DIR}/scenes.bin
        ${CMAKE_CURRENT_BINARY_DIR}/gen/story_gen.h
    COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_CURRENT_BINARY_DIR}/gen
    COMMAND ${ART_PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/tools/story.py ${CMAKE_CURRENT_SOURCE_DIR}/story/story.txt
        ${CMAKE_CURRENT_SOURCE_DIR}/images/story ${CMAKE_CURRENT_BINARY_DIR}/story.bin
        ${CMAKE_CURRENT_BINARY_DIR}/scenes.bin ${CMAKE_CURRENT_BINARY_DIR}/gen/story_gen.h
    DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/tools/story.py ${CMAKE_CURRENT_SOURCE_DIR}/tools/people.py
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/png2bin.py ${CMAKE_CURRENT_SOURCE_DIR}/story/story.txt ${scenes}
    VERBATIM
)
target_sources(RP_CosmicArc_II PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/gen/story_gen.h)
rp6502_asset(RP_CosmicArc_II story.bin ${CMAKE_CURRENT_BINARY_DIR}/story.bin)
rp6502_asset(RP_CosmicArc_II scenes.bin ${CMAKE_CURRENT_BINARY_DIR}/scenes.bin)

# Streamed OPL2 VGM Music Tracks
foreach(track Title Map Port Story Space Pirates Planet Harsh Lost)
    rp6502_asset(RP_CosmicArc_II ${track}.vgm music/${track}.vgm)
endforeach()

# Each mode's code: overlays (src/overlay.ld), cut out of the linked program
# as ROM:code<X>.bin and loaded when the mode starts. Relocations stay in the
# .elf for ovlcheck.py, which stops the build if one overlay uses another.
target_link_options(RP_CosmicArc_II PRIVATE -T ${CMAKE_CURRENT_SOURCE_DIR}/src/overlay.ld -Wl,--emit-relocs)
set_property(TARGET RP_CosmicArc_II APPEND PROPERTY LINK_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/src/overlay.ld)
add_custom_command(TARGET RP_CosmicArc_II POST_BUILD
    COMMAND ${ART_PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/tools/ovlcheck.py $<TARGET_FILE:RP_CosmicArc_II>.elf
    VERBATIM
)
foreach(n T M D S P)
    set(out ${CMAKE_CURRENT_BINARY_DIR}/code${n}.bin)
    add_custom_command(TARGET RP_CosmicArc_II POST_BUILD
        COMMAND ${CMAKE_OBJCOPY} -O binary --only-section=.ovl${n} $<TARGET_FILE:RP_CosmicArc_II>.elf ${out}
        BYPRODUCTS ${out}
        VERBATIM
    )
    rp6502_byproduct(RP_CosmicArc_II code${n}.bin ${out})
endforeach()

rp6502_executable(RP_CosmicArc_II DATA default RESET default)
# db: without one, the web player keeps no saves.
rp6502_web(RP_CosmicArc_II CONFIG [[
    db: 'RP_CosmicArc_II',
]])

target_include_directories(RP_CosmicArc_II PRIVATE src)
target_compile_options(RP_CosmicArc_II PRIVATE -Oz -fno-unroll-loops -Wall -Wextra)
target_link_options(RP_CosmicArc_II PRIVATE -Oz -Wl,-mllvm,-inline-threshold=0)

target_sources(RP_CosmicArc_II PRIVATE
    src/main.c
    src/achieve.c
    src/galaxy.c
    src/galgen.c
    src/input.c
    src/map.c
    src/math_fixed.c
    src/music.c
    src/opl.c
    src/overlay.c
    src/pause.c
    src/people.c
    src/planet.c
    src/port.c
    src/save.c
    src/saveload.c
    src/scene.c
    src/sfx.c
    src/space.c
    src/story.c
    src/talk.c
    src/title.c
    src/vgm.c
    src/video.c
)
