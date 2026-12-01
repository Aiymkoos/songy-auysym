# Полезные репозитории и ресурсы

Подборка для дальнейшего улучшения игры. Всё проверено (декабрь 2026): ссылка, лицензия, активность. Пометка **риск**: проект заброшен, тяжёлый для видеокарты или с неудобной лицензией.

## Что уже использовано

| Проект | Как использован |
|---|---|
| [panda3d/panda3d](https://github.com/panda3d/panda3d) (BSD-3) | движок; Audio3DManager — 3D-звук, FilterManager — постобработка, render-to-texture — камеры |
| [Moguri/panda3d-gltf](https://github.com/Moguri/panda3d-gltf) (BSD-3) | загрузка `site17.glb` |
| [pyinstaller/pyinstaller](https://github.com/pyinstaller/pyinstaller) | сборка `LastShift.exe` |
| [lettier/3d-game-shaders-for-beginners](https://github.com/lettier/3d-game-shaders-for-beginners) (BSD-3) | референс для зерна, аберрации и тумана (шейдеры написаны свои) |

## Графика

| Проект | Лицензия | Чем поможет |
|---|---|---|
| [Panda3D samples](https://github.com/panda3d/panda3d/tree/master/samples) | BSD-3 | `shadows` — тени от фонаря, `fireflies` — много источников света (deferred), `glow-filter`, `media-player` — видео на мониторах |
| [CommonFilters](https://docs.panda3d.org/1.10/python/programming/render-to-texture/common-image-filters) | BSD-3 | bloom, SSAO, объёмный свет. **Внимание:** конфликтует с уже подключённым FilterManager, использовать вместо него |
| [Moguri/panda3d-simplepbr](https://github.com/Moguri/panda3d-simplepbr) | BSD-3 | PBR-материалы, тени, туман, LUT; пригодится, если перейти на текстуры Poly Haven |
| [wezu/p3d_samples](https://github.com/wezu/p3d_samples) | CC0 (код) | deferred-освещение, GPU-частицы (пыль в луче фонаря) |
| [rayanalysis/panda3d-complexpbr](https://github.com/rayanalysis/panda3d-complexpbr) | BSD-3 | **риск:** нужен GLSL 4.30, для курсовой избыточен |
| [tobspr/RenderPipeline](https://github.com/tobspr/RenderPipeline) | MIT | **риск:** в основном 2016 год, тяжёлый |

## Движение и физика

| Проект | Лицензия | Чем поможет |
|---|---|---|
| [Bullet в Panda3D](https://docs.panda3d.org/1.10/python/programming/physics/bullet/character-controller) | BSD-3 | капсула персонажа вместо своей карты коллизий; ghost-узлы как триггеры зон |
| [fireclawthefox/panda3d-character-controller](https://github.com/fireclawthefox/panda3d-character-controller) | BSD-2 | **риск:** заброшен; можно подсмотреть логику камеры и выносливости |
| [TheCheapestPixels/panda3d-keybindings](https://github.com/TheCheapestPixels/panda3d-keybindings) | BSD-3 | переназначение клавиш, геймпад (альфа-версия) |

## Звук

| Проект | Лицензия | Чем поможет |
|---|---|---|
| [Audio3DManager](https://docs.panda3d.org/1.10/python/programming/audio/3d-audio) | BSD-3 | уже используется: стуки, звонок, шаги «за спиной» |
| [jiaaro/pydub](https://github.com/jiaaro/pydub) | MIT | офлайн-обработка голоса (радиоэффект), в сборку не входит |
| [spotify/pedalboard](https://github.com/spotify/pedalboard) | GPL-3 | то же; GPL допустим, потому что инструмент не входит в игру |

## Ассеты (CC0, без юридических рисков)

| Ресурс | Что взять |
|---|---|
| [Kenney: Factory Kit](https://kenney.nl/assets/factory-kit), [Impact Sounds](https://kenney.nl/assets/impact-sounds) | low-poly промышленные модели, звуки ударов |
| [Quaternius](https://quaternius.com) | модульные стены, двери, колонны |
| [Poly Haven](https://polyhaven.com), [ambientCG](https://ambientcg.com) | бетон, ржавчина, плитка (PBR) |
| [Freesound](https://freesound.org) | только звуки с фильтром CC0; для CC-BY нужно указать автора |

## Сюжет и интерфейс

| Проект | Лицензия | Чем поможет |
|---|---|---|
| [inkle/ink](https://github.com/inkle/ink) + [Inky](https://github.com/inkle/inky) | MIT | писать ветвления в редакторе с проверкой ошибок |
| [bladecoder/blade-ink-python](https://github.com/bladecoder/blade-ink-python) | Apache-2.0 | запуск ink-историй из Python (есть колесо для Windows) |
| [fireclawthefox/DirectGuiDesigner](https://github.com/fireclawthefox/DirectGuiDesigner) | BSD-2 | визуальная вёрстка меню DirectGUI |

## Сборка и CI

| Проект | Чем поможет |
|---|---|
| [build_apps](https://docs.panda3d.org/1.10/python/distribution/building-binaries) | штатная сборка Panda3D, конвертирует .glb в .bam |
| [pal1000/mesa-dist-win](https://github.com/pal1000/mesa-dist-win) | программный OpenGL на Windows-раннере GitHub, чтобы проверять рендер (`--verify`) в CI |

## Примеры игр на Panda3D

- [janEntikan/syndactyly](https://github.com/janEntikan/syndactyly): хоррор от первого лица. Лицензия GPL-3, только изучать, код не копировать.
- [Moguri/awesome-panda3d](https://github.com/Moguri/awesome-panda3d): каталог модулей и туториалов.

## Лицензии в курсовой

- **CC0:** указывать авторов не обязательно, но для честности перечислите их в CREDITS.
- **CC-BY:** обязательно указать автора, ссылку и лицензию.
- **CC-BY-NC:** лучше избегать.
- **MIT, BSD, Apache:** положить текст лицензии в сборку.
- **GPL:** не копировать код в игру.
