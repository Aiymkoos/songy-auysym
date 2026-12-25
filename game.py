"""Главный класс игры «Соңғы ауысым».

LastShift объединяет части игры:
    world.Site        — сцена, свет, камеры, фигура;
    player.Player     — движение от первого лица;
    audio.Audio       — звук и субтитры;
    events.ScriptedEvents — запланированные страшные события;
    threat.Hunt       — эпизоды «спрятаться / убежать»;
    interface.Display — интерфейс;
    StoryFlow, Console (примеси) — сюжет, пульт CCTV и магнитофон.

Состояние экрана хранится в self.mode:
    menu, walk, dialog, confirm, notes, entry, map, controls, pause, settings,
    cctv, reel, hide, photo, caught, ending, endings.
"""
import math
import os
import random
from pathlib import Path

from direct.showbase.ShowBase import ShowBase
from panda3d.core import ClockObject, ModifierButtons, TextNode, Vec3, WindowProperties

import i18n
from audio import Audio
from closeup import Closeup
from console import Console
from events import ScriptedEvents
from i18n import tr
from intro import Intro
from interface import ALERT, AMBER, PAPER, Display
from night import ROOT, SITE, Record, ending, read, under_shutter, zone
from photo import Photo
from player import Player
from screens import Screens, steps_of
from settings import (BRIGHTNESS_STEPS, FOV_STEPS, SENSITIVITY_STEPS, VOLUME_STEPS, Settings, next_value)
from story_flow import StoryFlow
from threat import Hunt
from watch import LastHour
from world import Site, filename

FONTS = {      # сначала шрифты из assets/fonts (кириллица + казахские буквы), затем запасные из Windows
    "regular": ("@NotoSerif-Regular.ttf", "georgia.ttf", "segoeui.ttf", "arial.ttf"),
    "bold": ("@NotoSerif-Bold.ttf", "georgiab.ttf", "segoeuib.ttf", "arialbd.ttf"),
    "mono": ("@LiberationMono-Regular.ttf", "consola.ttf", "cour.ttf"),
    "mono_bold": ("@LiberationMono-Bold.ttf", "consolab.ttf", "courbd.ttf"),
    "hand": ("@NotoSerif-Italic.ttf", "georgiai.ttf", "segoeui.ttf"),
}
MOVE_KEYS = ("w", "a", "s", "d", "arrow_left", "arrow_right", "arrow_up", "arrow_down")
FOCUS_DISTANCE = 3.25
PREVIEW_SPOT = (-11.2, 3.6, 1.62, 22, -3)      # вид на караулку в окне настроек, открытых из меню
AUDIO_MIX = .7          # общий запас громкости: 100% в настройках = 70% сигнала
NIGHT_THEME, NIGHT_SILENCE = 66.0, 50.0     # обход: сколько секунд звучит музыка и сколько после неё тихо


def profile_folder():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SongyAuysym"


class LastShift(StoryFlow, Console, ShowBase):
    def __init__(self, profile=None, language=None):
        ShowBase.__init__(self)
        self.disableMouse()
        self.setBackgroundColor(.015, .016, .02, 1)
        self.camLens.setNearFar(.06, 95)
        self.profile = profile or profile_folder()
        self.settings = Settings.load(self.profile / "settings.json")
        if language:
            self.settings.language = language
        self.settings.language = i18n.set_language(self.settings.language)
        self.camLens.setFov(self.settings.fov)
        self.load_fonts()
        self.slot = self.profile / "post17.json"
        self.record = Record()
        self.saved = Record.load(self.slot)
        self.x, self.y, self.heading, self.pitch = self.record.pos
        # Состояние экранов и эффектов.
        self.mode = "menu"
        self.elapsed = 0.0
        self.walk_time = 0.0
        self.next_noise = 36.0
        self.night_clock = 0.0       # где сейчас музыка обхода: тема или пауза
        self.torch = True
        self.torch_level = 1.0
        self.fear = 0.0
        self.channel = 1
        self.frozen = False
        self.reference_view = False
        self.feed_notice = ""
        self.scan_x, self.scan_z = -1.45, .55
        self.scan_mouse = self.scan_seen = None
        self.video = None
        self.reel = read("assets/reel.json")
        self.reel_head = 0.0
        self.reel_playing = False
        self.keys = {}
        self.target = None
        self.sequence = []
        self.toast, self.toast_until = "", 0.0
        self.caption, self.caption_until = "", 0.0
        self.save_warned = False
        self.settings_back = None
        self.page_back = None        # куда вернуться с экрана управления и карты
        self.rng = random.Random(23)
        # Подсистемы.
        self.audio = Audio(self)
        self.audio.master = self.settings.volume * AUDIO_MIX
        self.site = Site(self)
        self.closeup = Closeup(self)
        self.player = Player(self)
        self.hunt = Hunt(self)
        self.watch = LastHour(self)
        self.intro = Intro(self)
        self.photo = Photo(self)
        self.card_until = 0.0
        self.card_text = None
        self.events = ScriptedEvents(self)
        self.ui = Display(self)
        self.screens = Screens(self)
        self.audio.loop("rain", .3, (-21.7, 0, 1.6))
        self.exitFunc = self.on_exit
        self.bind()
        self.apply_screen()
        self.menu()
        self.taskMgr.add(self.tick, "site-shift")

    # --- запуск -------------------------------------------------------------------
    def load_fonts(self):
        """Шрифты Windows; если какого-то нет — запасной, а не падение игры."""
        system = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        bundled = ROOT / "assets" / "fonts"

        def face(names):
            for name in names:
                path = bundled / name[1:] if name.startswith("@") else system / name
                if path.exists():
                    try:
                        font = self.loader.loadFont(filename(path))
                    except OSError:
                        continue
                    if font and font.isValid():
                        font.setPixelsPerUnit(64)
                        return font
            return TextNode.getDefaultFont()
        self.font = face(FONTS["regular"])
        self.font_b = face(FONTS["bold"])
        self.font_m = face(FONTS["mono"])
        self.font_mb = face(FONTS["mono_bold"])
        self.font_hand = face(FONTS["hand"])

    def bind(self):
        # Shift — обычная клавиша бега. Без этого Panda3D считает его
        # модификатором и вместо "w" присылает "shift-w" — игрок не может бежать.
        if self.buttonThrowers:
            for thrower in self.buttonThrowers:
                thrower.node().setModifierButtons(ModifierButtons())
        if self.mouseWatcherNode:
            self.mouseWatcherNode.setModifierButtons(ModifierButtons())
        for key in MOVE_KEYS:
            self.accept(key, self.hold, [key, True])
            self.accept(key + "-up", self.hold, [key, False])
        for key in ("shift", "lshift", "rshift"):
            self.accept(key, self.hold, ["shift", True])
            self.accept(key + "-up", self.hold, ["shift", False])
        self.accept("e", self.use)
        self.accept("escape", self.escape)
        self.accept("f", self.flash)
        self.accept("m", self.toggle_map)
        self.accept("j", self.toggle_notes)
        self.accept("space", self.still)
        self.accept("r", self.compare_feed)
        self.accept("q", self.toggle_door)
        self.accept("z", self.radio_answer, [0])     # цифры на пульте — каналы, поэтому у рации свои клавиши
        self.accept("x", self.radio_answer, [1])
        self.accept("mouse1", self.mark_mouse)
        self.accept("enter", self.enter)
        for i in range(1, 10):
            self.accept(str(i), self.number, [i - 1])
        self.accept("window-event", self.window_event)

    def window_event(self, win):
        ShowBase.windowEvent(self, win)
        if hasattr(self, "ui"):
            self.ui.resize()
            props = win.getProperties() if hasattr(win, "getProperties") else None
            if self.mode == "walk" and props and not props.getForeground():
                self.pause()

    def apply_screen(self):
        if not hasattr(self.win, "requestProperties"):
            return
        props = WindowProperties()
        props.setForeground(True)
        props.setFullscreen(self.settings.fullscreen)
        if self.settings.fullscreen and self.pipe:
            props.setSize(self.pipe.getDisplayWidth(), self.pipe.getDisplayHeight())
        elif not self.settings.fullscreen:
            props.setSize(1280, 720)
        self.win.requestProperties(props)

    def on_exit(self):
        """Окно закрывают крестиком — сохраняем смену, если она идёт."""
        if self.mode not in ("menu", "ending", "endings") and not self.record.finished:
            self.save()
        self.settings.save(self.profile / "settings.json")

    def quit(self):
        self.userExit()

    # --- ввод -----------------------------------------------------------------------
    def hold(self, key, value):
        self.keys[key] = value

    def number(self, i):
        if self.mode == "cctv" and i < 4:
            self.select_feed(i)
        elif i < len(self.ui.buttons):
            self.ui.buttons[i]()

    def radio_answer(self, choice):
        """Z — номер поста, X — имя (вопрос по рации в «Последнем часе»)."""
        if self.watch.active and self.mode in ("walk", "cctv", "closeup"):
            self.watch.answer(choice)

    def enter(self):
        if self.mode == "walk":
            self.use()
        elif self.mode == "reel":
            self.splice()
        elif self.mode == "photo":
            self.photo.shoot()
        elif self.ui.quick:
            self.ui.quick()
        elif self.mode == "menu" and self.ui.buttons:
            self.ui.buttons[0]()

    def use(self):
        if self.mode == "closeup":
            return
        if self.mode == "photo":
            self.photo.shoot()
            return
        if self.mode == "cctv":
            self.inspect_feed()
            return
        if self.mode == "reel":
            self.splice()
            return
        if self.mode == "hide":
            self.hunt.leave_locker()
            return
        if self.mode != "walk":
            if self.ui.quick:
                self.ui.quick()
            return
        key = self.focus_station()
        if key:
            self.interact(key)

    def toggle_door(self):
        """Q — рольставня караулки (с пульта или рядом с дверью)."""
        if self.mode in ("walk", "cctv"):
            if self.watch.active and self.watch.dark:       # питания нет — опустить нечем
                self.audio.play("contact", .5)
                self.tell(tr("door_dead"), 4)
                return
            closing = not self.site.door_closed
            if closing and under_shutter(self.x, self.y):
                self.audio.play("contact", .5)
                self.tell(tr("door_blocked"), 4)
                return
            self.site.set_door(closing)
            if self.mode == "cctv":
                self.page("cctv")
                self.ui.cameras()
            elif closing and not self.watch.active:         # нажал случайно — подсказать, как открыть
                self.tell(tr("door_shut"), 5)

    def flash(self):
        if self.mode == "walk":
            self.torch = not self.torch
            self.audio.play("contact", .35)

    def escape(self):
        mode = self.mode
        if mode == "walk":
            self.pause()
        elif mode == "settings":
            (self.settings_back or self.pause)()
        elif mode in ("controls", "map") and self.page_back:
            self.page_back()
        elif mode == "ending":
            self.leave_ending()
        elif mode == "caught":
            self.retry()
        elif mode == "hide":
            self.hunt.leave_locker()
        elif mode == "closeup":
            self.closeup.abort()
        elif mode in ("confirm", "endings"):
            self.menu()
        elif mode == "menu":
            pass
        elif mode == "intro":
            if self.intro.options:          # ответ можно отложить: вернуться и подойти снова
                self.intro.close()
                self.walk()
            else:
                self.intro.skip()
        elif mode == "dialog" and self.record.finished:
            self.leave_ending()
        else:
            self.walk()

    def toggle_map(self):
        if self.mode == "walk" and not self.hunt.active:
            self.page_back = self.walk
            self.page("map")
            self.screens.plan(self.walk)
        elif self.mode == "map":
            self.page_back()

    def toggle_notes(self):
        if self.mode == "walk" and not self.hunt.active:
            self.notes()
        elif self.mode in ("notes", "entry"):
            self.walk()

    # --- экраны ----------------------------------------------------------------------
    def cursor(self, hide):
        if hasattr(self.win, "requestProperties"):
            props = WindowProperties()
            props.setCursorHidden(hide)
            # Во время обхода курсор не может уйти за окно — обзор мышью не «срывается».
            props.setMouseMode(WindowProperties.M_confined if hide else WindowProperties.M_absolute)
            self.win.requestProperties(props)
            if hide:
                self.win.movePointer(0, self.win.getXSize() // 2, self.win.getYSize() // 2)
                self.player.ignore_mouse = 2

    def page(self, mode):
        """Переключает экран: старый интерфейс удаляется целиком."""
        if self.mode == "reel" and mode != "reel":
            self.audio.local("original-reel").stop()
            self.reel_playing = False
        if self.mode == "closeup" and mode != "closeup":
            self.closeup.teardown()
        if self.mode == "photo" and mode != "photo":
            self.photo.close()
        self.mode = mode
        self.ui.clear()
        self.cursor(mode == "walk")
        for key in MOVE_KEYS:
            self.keys[key] = False

    def menu(self):
        self.audio.stop_voice()
        self.hunt.stop(done=False)
        if self.watch.active:
            self.watch.stop()
        self.site.phantom.vanish(quietly=True)
        self.intro.kind = None
        self.gallery = False
        if self.record.finished:                        # после финала в коридоре снова обычный свет
            self.record = Record()
        self.page("menu")
        self.saved = Record.load(self.slot)
        self.ui.menu(self.saved)
        self.menu_scene(0)

    def menu_scene(self, dt):
        """Главный экран: камера в начале коридора, в конце его стоит «Ауысымшы»."""
        t = self.elapsed
        self.camera.setPos(-20.4 + .3 * math.sin(t * .11), .55 + .12 * math.sin(t * .17), 1.4 + .015 * math.sin(t * .9))
        self.camera.lookAt(10, -.3 + .1 * math.sin(t * .13), 1.12)
        if dt and random.random() < dt * .3:
            self.site.lights.flicker("C", .3 + random.random() * .5, .9)
        self.ui.menu_tick(t)

    def ask(self, kind, title, body, options, small=False, paper=False, typewriter=False, hand=False):
        self.page("dialog")
        self.ui.dialog(kind, title, body, options, small, paper, typewriter, hand)

    def walk(self):
        self.page("walk")
        self.ui.hud()
        self.repose()
        self.hunt.check_start()
        self.update_hud()

    def pause(self):
        self.page("pause")
        self.save()
        short = bool(self.record.route)
        keys = tr("hud_keys").rsplit("    ", 1)[0]          # без последней: из паузы и так выходят ESC
        self.ui.dialog(tr("pause_kind"), tr("pause_title"), tr("short_pause" if short else "pause_body") + "\n\n" + keys,
                       [(tr("resume"), self.walk), (tr("controls_title"), lambda: self.controls_page(self.pause)),
                        (tr("settings"), lambda: self.settings_page(self.pause)),
                        (tr("to_menu" if short else "save_quit"), self.menu)])

    def settings_page(self, back=None):
        """Настройки: каждая строка переключает значение по кругу, слева видно, что изменилось."""
        self.settings_back = back or self.settings_back or self.pause
        s = self.settings

        def change(update):
            def run():
                update()
                self.apply_settings()
                self.audio.play("contact")
                self.settings_page()
            return run

        def language():
            codes = i18n.available()
            s.language = codes[(codes.index(i18n.current) + 1) % len(codes)]

        def volume():
            s.volume = next_value(VOLUME_STEPS, s.volume)

        def sensitivity():
            s.sensitivity = next_value(SENSITIVITY_STEPS, s.sensitivity)

        def fov():
            s.fov = next_value(FOV_STEPS, s.fov)

        def brightness():
            s.brightness = next_value(BRIGHTNESS_STEPS, s.brightness)

        def screen():
            s.fullscreen = not s.fullscreen
            self.apply_screen()

        def smooth():
            s.smooth_mouse = not s.smooth_mouse

        def subtitles():
            s.subtitles = not s.subtitles

        def marker():
            s.objective_marker = not s.objective_marker
        on_off = {True: tr("on"), False: tr("off")}
        steps = steps_of(s)
        rows = [("language", i18n.LANGUAGE_NAMES[i18n.current], 0, 1, change(language)),
                ("volume", f"{s.volume * 100:.0f}%", *steps["volume"], change(volume)),
                ("sensitivity", f"{s.sensitivity:.2f}", *steps["sensitivity"], change(sensitivity)),
                ("fov", f"{s.fov}°", *steps["fov"], change(fov)),
                ("brightness", f"{s.brightness * 100:.0f}%", *steps["brightness"], change(brightness)),
                ("screen", tr("screen_full") if s.fullscreen else tr("screen_window"), 0, 1, change(screen)),
                ("smooth", on_off[s.smooth_mouse], 0, 1, change(smooth)),
                ("subtitles", on_off[s.subtitles], 0, 1, change(subtitles)),
                ("marker", on_off[s.objective_marker], 0, 1, change(marker))]
        self.page("settings")
        if self.settings_back == self.menu:             # на картинке слева — караулка, а не тёмный коридор
            self.camera.setPos(*PREVIEW_SPOT[:3])
            self.camera.setHpr(*PREVIEW_SPOT[3:], 0)
        self.screens.settings(rows, self.settings_back)

    def controls_page(self, back):
        """Клавиатура и мышь: какая клавиша что делает."""
        self.page_back = back
        self.page("controls")
        self.screens.controls(back)

    def tour_page(self):
        """Карта объекта из меню: помещения, камеры и путь Сменщицы."""
        self.page_back = self.menu
        self.page("map")
        self.screens.plan(self.menu, tour=True)

    def apply_settings(self):
        s = self.settings
        self.audio.master = s.volume * AUDIO_MIX
        self.camLens.setFov(s.fov)
        if s.language != i18n.current:
            i18n.set_language(s.language)
            self.site.relabel()
        s.save(self.profile / "settings.json")

    def toggle_language(self):
        codes = i18n.available()
        self.settings.language = codes[(codes.index(i18n.current) + 1) % len(codes)]
        self.apply_settings()
        self.menu()

    # --- сообщения и эффекты ------------------------------------------------------------
    def tell(self, text, seconds=4):
        """Короткая подсказка внизу экрана."""
        self.toast, self.toast_until = text, self.elapsed + seconds

    def subtitle(self, text, seconds=4):
        """Субтитр звука или реплики (можно отключить в настройках)."""
        if self.settings.subtitles:
            self.caption, self.caption_until = text, self.elapsed + seconds

    def scare(self, amount):
        self.fear = max(self.fear, min(1.0, amount))

    def behind(self, distance):
        return self.hunt.behind_player(distance)

    def save(self):
        self.record.pos = [self.x, self.y, self.heading, self.pitch]
        if self.record.route:       # короткая версия не трогает сохранение полной смены
            return
        if not self.record.save(self.slot) and not self.save_warned:
            self.save_warned = True
            self.tell(tr("save_failed"), 6)

    # --- пойман / повтор -------------------------------------------------------------------
    def caught(self, message):
        self.page("caught")
        self.audio.play("static")
        self.audio.play("stinger", .8)
        self.ui.dialog(tr("signal_lost_kind"), tr("signal_lost"), message, [(tr("retry"), self.retry)])

    def retry(self):
        """Повтор эпизода с контрольной точки."""
        if self.record.step.get("watch"):
            self.watch.retry()
            return
        kind = self.hunt.kind
        params = self.hunt.params
        self.hunt.stop(done=False)
        self.site.lights.reset()
        if kind == "escape":
            self.x, self.y, self.heading, self.pitch = params["retry"]
        else:
            self.x, self.y, self.heading, self.pitch = 20.7, 12.6, 155, 0   # перед столом регистратора
        self.player.reset()
        self.walk()

    # --- фокус и HUD ------------------------------------------------------------------------
    def repose(self):
        self.player.pose(0.0)

    def motion(self, dt):
        """Один шаг движения (используется и автоматической проверкой)."""
        self.player.look(dt)
        self.player.move(dt)
        self.player.pose(dt)

    def focus_station(self):
        """Точка осмотра, на которую смотрит игрок (в своей комнате, не дальше 3.25 м)."""
        forward = self.camera.getQuat(self.render).getForward()
        eye = self.camera.getPos()
        current = zone(self.x, self.y)
        found = []
        for key, (title, x, y, z, room) in SITE["stations"].items():
            if current != room:
                continue
            delta = Vec3(x - eye.x, y - eye.y, z - eye.z)
            distance = delta.length()
            if distance > FOCUS_DISTANCE or distance < .03:
                continue
            dot = delta.dot(forward) / distance
            if dot > .70:
                found.append((dot - .064 * distance, key))
        return max(found)[1] if found else None

    def update_hud(self):
        record = self.record
        if not self.ui.header:
            return
        area = zone(self.x, self.y)
        name = next((room[1] for room in SITE["rooms"] if room[0] == area), i18n.corridor_name())
        self.ui.header.setText(record.chapter[1] + "   /   " + name.upper())
        case = record.case
        if case:
            count = len(record.stamps.get(case["id"], []))
            action = tr("return_to_log") if count == 3 else tr("gather")
            text = tr("case_progress", id=case["id"], action=action, count=count)
        else:
            text = record.step["obj"]
        if self.watch.active:
            text = self.watch.status()
        self.ui.body.setText(text)
        self.ui.body.setTextColor(*(ALERT if self.watch.alarm() else PAPER))
        self.ui.show_card(self.card_text, self.card_until - self.elapsed)
        self.ui.show_marker(self.marker() if self.settings.objective_marker and not self.hunt.active else None)
        self.ui.show_keys(len(self.record.past()) < 2)
        self.target = self.focus_station()
        self.ui.put(self.ui.hint, "[E]   " + SITE["stations"][self.target][0] if self.target else "")
        self.ui.put(self.ui.sub, self.current_line())
        self.ui.put(self.ui.act, self.watch.key_hint())
        self.ui.show_stamina(self.player.stamina, self.player.winded)

    def current_line(self):
        """Что сейчас внизу экрана: реплика, субтитр звука или подсказка."""
        voice = self.audio.caption() if self.settings.subtitles else ""
        if voice:
            return voice
        if self.elapsed < self.caption_until:
            return self.caption
        return self.toast if self.elapsed < self.toast_until else ""

    # --- главный цикл -------------------------------------------------------------------------
    def tick(self, task):
        raw = ClockObject.getGlobalClock().getDt()
        dt = min(.065, raw)
        self.elapsed += dt
        self.fear = max(0.0, self.fear - dt * .2)
        if self.mode == "walk":
            self.motion(dt)
            self.walk_time += dt
            self.hunt.check_start()
            self.hunt.update(dt)
            self.watch.update(dt)
            if self.mode == "walk":
                self.update_hud()
            self.ambient_noise()
        elif self.mode == "hide":
            self.hunt.update(dt)
            if self.ui.sub:
                self.ui.put(self.ui.sub, self.audio.caption() or tr("hiding"))
        elif self.mode == "reel":
            self.reel_tick(raw)
        elif self.mode == "closeup":
            self.closeup.tick(dt)
            self.watch.update(dt)               # в «Последний час» время идёт и за работой
        elif self.mode == "cctv":
            self.scan_tick(dt)
            self.watch.update(dt)
            if self.mode == "cctv":
                self.ui.put(self.ui.sub, self.current_line())
                if self.watch.active and self.ui.watch_status:
                    self.ui.watch_status.setText(self.watch.status())
                    self.ui.watch_status.setTextColor(*(ALERT if self.watch.alarm() else AMBER))
                    lost = self.watch.jammed(self.channel) and not self.reference_view
                    self.ui.put(self.ui.signal, tr("no_signal") if lost else "")
                    self.ui.put(self.ui.act, self.watch.key_hint())
        elif self.mode == "menu":
            self.menu_scene(dt)
        elif self.mode == "intro":
            self.intro.update(dt)
        elif self.mode == "photo":
            self.photo.update(dt)
        elif self.mode in ("controls", "map"):
            self.screens.tick(dt)
        self.ui.reveal(dt)
        self.events.update(dt, self.mode == "walk")
        self.torch_level = self.torch_flicker()
        levels, focus = self.ambient_levels()
        self.audio.update(dt, levels, focus, self.music(dt))
        self.site.update(self, dt)
        return task.cont

    def show_chapter(self):
        """Карточка главы: время, название и что сейчас происходит."""
        chapter = self.record.chapter
        summary = chapter[3] if len(chapter) > 3 and not self.record.route else ""
        self.card_text = (chapter[1], chapter[2], summary)
        self.card_until = self.elapsed + 6.0

    def marker(self):
        """Ближайшая цель для маркера: (точка, подпись) или None."""
        if self.watch.active and not self.watch.job:
            return None
        best = None
        for key in [self.watch.job] if self.watch.active else self.record.tasks():
            _, x, y, z, _ = SITE["stations"][key]
            distance = math.hypot(x - self.x, y - self.y)
            if best is None or distance < best[0]:
                best = (distance, Vec3(x, y, z))
        if not best or best[0] < 2.2:
            return None
        relative = self.camera.getRelativePoint(self.render, best[1])
        return relative, f"{best[0]:.0f} м" if i18n.current == "ru" else f"{best[0]:.0f} м"

    def torch_flicker(self):
        """Фонарь моргает, когда рядом фигура."""
        if not self.torch:
            return 0.0
        if self.site.phantom.active or (self.hunt.active and self.fear > .5):
            return 1.0 if self.rng.random() > .22 else .12
        return 1.0

    def ambient_noise(self):
        """Редкие посторонние звуки за спиной во второй половине ночи."""
        if self.walk_time <= self.next_noise:
            return
        self.next_noise = self.walk_time + 30 + self.rng.uniform(0, 25)
        if self.record.index > 6 and not self.hunt.active:
            name = self.rng.choice(("knocks", "static", "creak"))
            self.audio.play_at(name, self.behind(self.rng.uniform(4, 9)), .55)

    def ambient_levels(self):
        active = self.mode in ("walk", "intro", "cctv", "dialog", "hide", "photo", "caught", "reel")
        basement = zone(self.x, self.y) == "T"
        hunting = self.hunt.active
        levels = {
            "plant": .14 if basement else .36,
            "drain": 0.0 if hunting and basement else (.45 if basement else .03),
            "hum": .4 * self.site.lights.emergency,
            "heart": min(.9, self.fear * 1.1) if self.fear > .3 else 0.0,
            "breath": .6 if self.mode == "hide" else (.5 if self.player.winded else 0.0),
        }
        return levels, (1.0 if active else .12)

    def music(self, dt):
        """Какая тема нужна сейчас и как громко: (имя, 0..1)."""
        mode = self.mode
        if mode == "ending" or (mode == "intro" and self.record.finished):
            return "end-" + ending(self.record.flags), 1.0
        if mode in ("menu", "confirm", "endings") or (mode == "intro" and self.intro.kind in ("full", "short")) or (
                mode == "settings" and self.settings_back == self.menu) or (
                mode in ("controls", "map") and self.page_back == self.menu):
            return "music-menu", .9
        if mode in ("reel", "caught"):       # запись слушают в тишине
            return None, 0.0
        paused = .4 if mode in ("pause", "settings", "controls", "map", "notes", "entry") else 1.0
        if self.hunt.active:
            return "music-chase", (.35 if mode == "hide" else 1.0) * paused
        if self.watch.active:
            return "music-hour", paused
        # Обход: тема звучит один раз, потом долгая тишина — иначе она перестаёт пугать.
        self.night_clock = (self.night_clock + dt) % (NIGHT_THEME + NIGHT_SILENCE)
        if self.night_clock > NIGHT_THEME:
            return None, 0.0
        return "music-night", (.5 if mode == "closeup" else .9) * paused
