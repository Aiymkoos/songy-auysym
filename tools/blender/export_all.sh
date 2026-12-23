#!/bin/sh
# Пересборка моделей тремя процессами сразу: sh tools/blender/export_all.sh [имя,имя]
# Экспорт из Blender в assets_src/blender, затем сборка .bam в assets/models.
cd "$(dirname "$0")/../.." || exit 1
BLENDER="${BLENDER:-C:/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
mkdir -p qa
for i in 1 2 3; do
  "$BLENDER" -b -t 6 --factory-startup -P tools/blender/export_models.py -- assets_src/blender ${1:+--only "$1"} --part $i/3 > qa/export_$i.log 2>&1 &
done
wait
grep -hE "FAILED|Traceback|Error:" qa/export_[123].log
echo "exported $(grep -hc EXPORTED qa/export_[123].log | paste -sd+ | sed 's/+/ + /g')"
[ -n "$NOBUILD" ] || .venv/Scripts/python.exe tools/build_models.py ${1:+--only "$1"} | grep -c "^built"
