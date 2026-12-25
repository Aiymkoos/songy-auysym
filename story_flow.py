"""Сюжетная часть игры: осмотр точек, сцены, расследования, финалы.

Класс StoryFlow — «примесь» (mixin) к главному классу LastShift: методы
пользуются его состоянием (self.record, self.ui, self.audio, ...).
Сюжет идёт по шагам data/night.json. Вместо окон с текстом шаг показывают:
задание крупным планом (closeup), сцена с одной строкой и ответами (intro)
или просто голос с субтитром. Полный текст шага остаётся в журнале [J].
На некоторых шагах открывается расследование из data/cases.json — тогда нужно
сфотографировать три улики (photo) и выбрать верный вывод в журнале.
"""
import re

from i18n import tr
from intro import look_at
from night import NIGHT, SITE, START_POS, STORY, Record, ending, nearest_walkable

ENDING_ORDER = ("normal", "breach", "last")
# Шаги, у которых есть своя сцена (intro.SHOTS); остальные показывают взгляд на предмет (intro.look_at).
SCENES = {"feed-ghost-warehouse": "ghost", "feed-ghost-switchroom": "ghost-relay", "feed-ghost-self": "ghost-self",
          "seal-original": "reel", "phone-bird": "call", "radio-handover": "handover", "log-final": "archive"}
ROOMS = "GWET"                                                      # помещение по номеру канала
REPLIES = {"phone-bird": ("say-reply_bird", "say-reply_echo")}      # ответы, записанные голосом


class StoryFlow:
    gallery = False         # финал открыт с экрана «Концовки»: после него — обратно к выбору

    # --- начало и продолжение смены ----------------------------------------------
    def request_new(self):
        if self.saved and not self.saved.finished:
            self.ask(tr("archive"), tr("new_question"), tr("new_warning"),
                     [(tr("keep_old"), self.resume_save), (tr("restart"), self.new)])
            self.mode = "confirm"
        else:
            self.new()

    def new(self):
        """Вступление перед сменой: где вы, что случилось и чего нельзя делать."""
        def start():
            self.record = Record()
            self.photo.prints.clear()
            self.restore()
            self.show_chapter()
            self.tell(tr("arrival"), 7)
        self.prologue("full", Record(), start)

    def prologue(self, kind, record, start):
        """Сцена вступления идёт на фоне поста в том виде, в каком начнётся смена."""
        self.record = record
        self.site.lights.reset()
        self.intro.start(kind, start)

    def new_short(self):
        """Короткая версия: своё вступление и шесть шагов; сохранение полной смены не меняется."""
        def start():
            self.record = Record.short()
            self.restore()
            self.show_chapter()
            self.audio.play("bell")
            self.tell(tr("short_start"), 9)
        self.prologue("short", Record.short(), start)

    def resume_save(self):
        if self.saved:
            self.record = self.saved
            self.restore()

    def restore(self):
        """Ставит игрока в сохранённую точку и сбрасывает временное состояние."""
        self.x, self.y, self.heading, self.pitch = self.record.pos
        self.x, self.y = nearest_walkable(self.x, self.y)
        self.hunt.stop(done=False)
        self.hunt.done_step = None
        self.events.reset()
        self.audio.stop_all_loops()
        self.audio.loop("rain", .3, (-21.7, 0, 1.6))
        self.site.lights.reset()
        if self.site.door_closed:           # рольставня могла остаться опущенной с прошлой смены
            self.site.set_door(False)
        self.player.reset()
        self.torch = True
        self.fear = 0.0
        self.next_noise = self.walk_time + 35
        self.walk()
        self.save()

    # --- осмотр точек ----------------------------------------------------------------
    def interact(self, key):
        record = self.record
        case = record.case
        self.audio.play("contact", .55)
        self.audio.stop_station(key)
        if self.watch.active and key in self.watch.broken:
            self.watch.repair(key)
            return
        if self.hunt.active:
            if key == "locker" and self.hunt.kind == "basement":
                self.hunt.enter_locker()
            elif key == "exit" and self.hunt.kind == "escape":
                self.hunt.start_unbolt()
            return
        if case and key in record.tasks():
            if key == "log":
                self.case_verdict(case)
            else:
                def stamp():
                    record.collect(key)
                    self.save()
                    self.walk()
                self.photo.aim(key, stamp)
            return
        if key == "door":
            self.toggle_door()
            return
        if key == "monitor" and not (self.record.step.get("watch") and not self.watch.active and not case):
            self.select_feed(self.channel)
            return
        if case and key == "log":
            missing = ", ".join(SITE["stations"][s][0] for s in record.tasks())
            self.tell(tr("remaining", items=missing), 6)
            return
        if not case and key == record.step["st"]:
            self.story_dialog()
            return
        if key == "rules":
            self.rules_page(0, self.walk)
        elif key == "log":
            self.notes()
        else:
            last = next((step for step in reversed(record.past()) if step["st"] == key), None)
            if not last or not self.say_line(last):
                self.tell(tr("inspected"))

    # --- расследования -------------------------------------------------------------------
    def case_opened(self, case):
        """Новое расследование: карточка на экране, дальше ведут метки у улик."""
        self.audio.play("bell")
        self.card_text = (tr("case") + " " + case["id"], case["title"], tr("case_card"))
        self.card_until = self.elapsed + 6.0

    def case_verdict(self, case, error=False):
        """Три снимка на столе и один вопрос."""
        def choose(i):
            if i != case["correct"]:
                self.audio.play("static", .5)
                self.case_verdict(case, True)
                return
            self.record.close_case(tr("case_note", id=case["id"], title=case["title"]))
            self.save()
            self.audio.play("contact")
            if self.record.step["st"] == "log":
                self.story_dialog()
            else:
                self.walk()
                self.tell(case["hint"], 7)
        self.page("dialog")
        cards = [(self.photo.prints.get((case["id"], item[0])), tr(f"note_{case['id']}_{item[0]}")) for item in case["items"]]
        self.ui.verdict(tr("expertise") + "   /   " + case["id"] + "   /   " + case["title"], case["question"], cards,
                        [(s, lambda i=i: choose(i)) for i, s in enumerate(case["options"])],
                        tr("wrong_version") if error else "")

    # --- документы ---------------------------------------------------------------------------
    def eleventh_rule(self):
        return next((step for step in NIGHT if step.get("eleventh")), None)

    def rules_page(self, page, done):
        """Инструкция: лист с рисунками десяти правил; второй лист (11-е правило) — после его находки."""
        eleventh = self.eleventh_rule()
        if page == 0:
            self.page("dialog")
            if eleventh is not None and self.record.passed(eleventh["id"]):
                option = (tr("next_sheet"), lambda: self.rules_page(1, done))
            else:
                option = (tr("close_instruction"), done)
            self.ui.rules(STORY["rules"], option)
            return
        self.ask(tr("instruction", n=2), tr("rules_title"), self.record.narration(eleventh),
                 [(tr("close_instruction"), done)], True, paper=True, hand=True)

    def notes(self, page=0):
        """Журнал дежурства: все записи смены, по 6 на лист."""
        self.page("notes")
        ui = self.ui
        ui.shade()
        rows = list(reversed(self.record.notes))
        max_page = max(0, (len(rows) - 1) // 6)
        from interface import FADE, STEEL, PAPER
        ui.text(tr("notes_title"), -1.58, .73, .105, PAPER, True)
        ui.text(tr("sheet", page=page + 1, total=max_page + 1) + "      " + self.record.chapter[2].upper(),
                -1.58, .54, .045, STEEL, mono=True)
        for i, (title, body) in enumerate(rows[page * 6:page * 6 + 6]):
            ui.btn(title, -1.55, .42 - .145 * i, 3.08, lambda t=title, b=body: self.note(t, b, page))
        if not rows:
            ui.text(tr("notes_empty"), -1.52, .24, .06, FADE)
        if page:
            ui.btn(tr("back"), -1.55, -.58, .55, lambda: self.notes(page - 1), False)
        if page < max_page:
            ui.btn(tr("next"), -.91, -.58, .55, lambda: self.notes(page + 1), False)
        ui.btn(tr("rules_button"), -.26, -.58, .92, lambda: self.rules_page(0, lambda: self.notes(page)), False)
        ui.btn(tr("close"), .76, -.58, .78, self.walk, False)
        ui.footer(tr("notes_footer"))

    def note(self, title, body, page):
        self.page("entry")
        self.ui.dialog(tr("shift_archive"), title, body, [(tr("to_notes"), lambda: self.notes(page))])

    # --- шаг сюжета ------------------------------------------------------------------------
    def story_dialog(self):
        """Игрок подошёл к цели: сначала задание крупным планом, потом сцена."""
        if not self.open_closeup(self.record.step):
            self.story_scene(self.record.step)

    def story_scene(self, step, wrong=False):
        """Шаг сюжета без окна: одна строка голосом и, если нужно, выбор ответа."""
        if step.get("watch"):               # «Последний час» начинается сразу за пультом
            self.walk()
            self.watch.start()
            self.select_feed(self.channel)
            return
        if step.get("reel"):
            self.open_reel()
            return
        if step.get("escape"):              # дверь уже открыта: сразу финал
            self.advance()
            return
        if step.get("rules"):
            self.rules_page(0, self.advance)
            return
        if "puzzle" in step and not self.closeup.available:
            self.sequence = []
            self.puzzle()
            return

        def choose(i):
            if i != step.get("correct", i):
                self.audio.play("static", .55)
                self.story_scene(step, True)
            else:
                self.advance(i)
        options = [(label, lambda i=i: choose(i)) for i, label in enumerate(step["opts"])]
        if "ghost" in step:
            self.site.lights.flicker(ROOMS[step["ghost"]], 4, .8)
        if step["id"] in SCENES:
            self.intro.start(SCENES[step["id"]], self.advance, options)
        elif options or not (step.get("closeup") or step["st"].startswith("feed")):
            line = "wrong_answer" if wrong else self.line(step)
            shots = look_at(self.camera.getPos(), SITE["stations"][step["st"]][1:4], line, self.torch, step.get("speaker"))
            self.intro.start("look", self.advance, options, shots)
        else:                               # предмет уже осмотрен крупным планом или на экране: только голос
            self.advance()
            self.say_line(step)

    @staticmethod
    def line(step):
        """Ключ короткой строки шага в data/lang/ui.json (голос — assets/say-<ключ>.kk.ogg)."""
        return "line_" + step["id"].replace("-", "_")

    def say_line(self, step):
        """Короткая строка шага поверх обхода: голосом с субтитром или подсказкой. False — строки нет."""
        key = self.line(step)
        text = tr(key)
        if text == key:
            return False
        if not self.audio.voice("say-" + key, text, tr("speaker_" + step["speaker"]) if "speaker" in step else ""):
            self.tell(text, 6)
        return True

    def open_closeup(self, step):
        """Шаг с полем "closeup": сначала задание крупным планом, потом запись/выбор."""
        spec = step.get("closeup")
        if not spec or not self.closeup.available or getattr(self, "closeup_passed", None) == step["id"]:
            return False
        spec = dict(spec)
        kind = spec.pop("kind")

        def done():
            self.closeup_passed = step["id"]
            self.story_scene(step)
        try:
            self.closeup.open(kind, done, step, **spec)
        except Exception as error:          # сцена не собралась — шаг проходится как раньше
            print("closeup failed:", kind, error)
            self.closeup.teardown()
            self.closeup.available = False
            return False
        return True

    def puzzle(self, error=False):
        """Последовательность рукояток/дорожек: нужно нажать в верном порядке."""
        step = self.record.step

        def press(word):
            if word != step["puzzle"][len(self.sequence)]:
                self.audio.play("static")
                self.sequence = []
                self.puzzle(True)
                return
            self.sequence.append(word)
            self.audio.play("contact")
            if len(self.sequence) == len(step["puzzle"]):
                self.advance()
            else:
                self.puzzle()
        slots = "  /  ".join(self.sequence + ["—"] * (len(step["puzzle"]) - len(self.sequence)))
        body = step["body"] + "\n\n" + (tr("circuit_reset") + " " if error else "") + slots
        self.ask(tr("manual"), step["title"], body, [(w, lambda w=w: press(w)) for w in step["buttons"]])

    def advance(self, i=0, note=None):
        """Завершает шаг сюжета и переходит к следующему."""
        step = self.record.step
        replies = step.get("replies")
        entry = tr("your_entry", choice=step["opts"][i]) if step["opts"] else None
        chapter_before = self.record.chapter[0]
        self.record.advance(i, note, entry)
        self.save()
        if self.record.finished:
            self.show_ending()
            return
        self.walk()
        if self.record.chapter[0] != chapter_before:
            self.show_chapter()
        upcoming = self.record.step
        if self.record.case:
            self.case_opened(self.record.case)
        elif upcoming.get("bell"):
            self.audio.play("bell")
            self.tell(tr("call"), 5)
        if replies:
            voiced = REPLIES.get(step["id"])
            said = re.search("«.+?»", replies[i])[0] if voiced else replies[i]       # только сами слова, без описания
            if not voiced or not self.audio.voice(voiced[i], said.strip("«»"), tr("speaker_aliya")):
                self.tell(said, 8)
        if step.get("double"):
            # Игрок видел себя на записи — и женщину за спиной.
            self.audio.play("stinger", .55)
            self.player.shake(.4)
            self.scare(.7)
            self.site.lights.flicker("G", 1.2, .9)
            self.tell(tr("behind_you"), 5)

    def survive(self, escaped):
        """Погоня в подвале закончилась: игрок поднялся наверх или переждал в шкафу."""
        self.audio.play("knocks", .45)
        step = self.record.step
        self.advance(note=tr("escaped_account") if escaped else self.record.narration(step))
        self.say_line(step)

    def endings_page(self):
        """Из меню: три концовки, любую можно посмотреть сразу."""
        self.page("endings")
        self.screens.endings(self.menu, self.play_ending)

    def play_ending(self, key):
        """Сцена финала без прохождения; сохранение полной смены не меняется."""
        self.record = Record.finale(key)
        self.x, self.y = START_POS[:2]
        self.fear = 0.0
        self.site.lights.reset()
        self.gallery = True
        self.show_ending()

    def leave_ending(self):
        (self.endings_page if self.gallery else self.menu)()

    def show_ending(self):
        key = ending(self.record.flags)
        self.audio.stop_voice()
        self.audio.stop_all_loops()
        self.intro.start("end-" + key, lambda: self.ending_title(key))

    def ending_title(self, key):
        """Название финала поверх последнего кадра; весь текст — по желанию."""
        title, subtitle, text = STORY["endings"][key]
        self.page("ending")

        def story():
            self.page("ending")
            self.ui.dialog(tr("ending_kind", name=subtitle.upper()), title, text, [(tr("return"), lambda: self.ending_title(key))])
        self.ui.ending(title, subtitle, tr("ending_footer", n=ENDING_ORDER.index(key) + 1),
                       (tr("endings_more" if self.gallery else "to_menu"), self.leave_ending), (tr("ending_story"), story))
