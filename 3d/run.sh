#!/bin/bash
# uso: ./run.sh arquivo.py argumentos
"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup -P "$1" -- "${@:2}" 2>&1 | grep -E "^OK|Error|error|line [0-9]|^  +[a-zA-Z\^]" | head -${LINES_MAX:-40}
