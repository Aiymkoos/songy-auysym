#!/bin/sh
# Рендер всех партий каталога в высоком качестве: sh tools/blender/render_all.sh [папка]
OUT=${1:-qa/blender/catalog_final}
BL="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
for b in light seats boxes racks tanks boxes2 modular tech small extra extra2; do
  "$BL" -b --factory-startup -P tools/blender/catalog.py -- "$OUT" $b final 2>&1 | grep -E "FAILED|RENDERED|Traceback|Error:"
done
echo ALL DONE
