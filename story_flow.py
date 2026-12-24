"""Сюжетная часть игры: осмотр точек, документы, расследования, финалы.

Класс StoryFlow — «примесь» (mixin) к главному классу LastShift: методы
пользуются его состоянием (self.record, self.ui, self.audio, ...).
Сюжет идёт по шагам data/night.json; на некоторых шагах открывается
расследование из data/cases.json — тогда нужно собрать три улики и
выбрать верный вывод в журнале.
"""
import i18n
from i18n import tr
from night import NIGHT, SITE, STORY, Record, ending

ENDING_ORDER = ("normal", "breach", "last")


class StoryFlow:
    # --- начало и продолжение смены ----------------------------------------------
    def request_new(self):
        if self.saved and not self.saved.finished:
            self.ask(tr("archive"), tr("new_question"), tr("new_warning"),
                     [(tr("keep_old"), self.resume_save), (tr("restart"), self.new)])
            self.mode = "confirm"
        else:
            self.new()

    def new(self):
        """Брифинг перед сменой: кто вы, что случилось и что делать."""
        def start():
            self.record = Record()
            self.restore()
            self.show_chapter()
            self.tell(tr("arrival"), 7)
        self.ask(tr("brief_kind"), tr("brief_title"), tr("brief_body"), [(tr("brief_go"), start)], small=True, paper=True)

    def resume_save(self):
        if self.saved:
            self.record = self.saved
            self.restore()

    def restore(self):
        """Ставит игрока в сохранённую точку и сбрасывает временное состояние."""
        self.x, self.y, self.heading, self.pitch = self.record.pos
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
                _, title, body = next(item for item in case["items"] if item[0] == key)

                def stamp():
                    record.collect(key)
                    self.save()
                    self.walk()
                self.ask(tr("case") + " " + case["id"] + "   /   " + case["title"].upper(), title, body,
                         [(tr("add_evidence"), stamp)], paper=True)
            return
        if key == "door":
            self.toggle_door()
            return
        if key == "monitor" and not (self.record.step.get("watch") and not self.watch.active and not case):
            self.select_feed(self.channel)
            return
        if case and key == "log":
            missing = ", ".join(SITE["stations"][s][0] for s in record.tasks())
            self.ask(tr("case") + " " + case["id"], case["title"],
                     case["intro"] + "\n\n" + tr("remaining", items=missing), [(tr("to_round"), self.walk)])
            return
        if not case and key == record.step["st"]:
            self.story_dialog()
            return
        if key == "rules":
            self.rules_page(0, self.walk)
        elif key == "log":
            self.notes()
        else:
            last = next((step for step in reversed(NIGHT[:record.index]) if step["st"] == key), None)
            if last:
                self.ask(tr("reinspect"), SITE["stations"][key][0], record.narration(last), [(tr("return"), self.walk)])
            else:
                self.tell(tr("inspected"))

    # --- расследования -------------------------------------------------------------------
    def case_verdict(self, case, error=False):
        def choose(i):
            if i != case["correct"]:
                self.audio.play("static", .5)
                self.case_verdict(case, True)
                return
            self.record.close_case(tr("case_note", id=case["id"], title=case["title"]))
            self.save()
            self.audio.play("contact")
            if self.record.step["st"] == "log":
                action = (tr("write_record"), self.story_dialog)
            else:
                action = (tr("continue_round"), self.walk)
            self.ask(tr("case") + " " + case["id"] + "   /   " + tr("closed"), case["title"], case["hint"], [action])
        answers = [(s, lambda i=i: choose(i)) for i, s in enumerate(case["options"])]
        answers.append((tr("reread"), lambda: self.case_file(case)))
        self.ask(tr("expertise") + "   /   " + case["id"], case["title"],
                 (tr("wrong_version") + "\n\n" if error else "") + case["question"], answers, paper=True)

    def case_file(self, case):
        def inspect(title, body):
            self.ask(tr("appendix") + "   /   " + case["id"], title, body,
                     [(tr("to_testimony"), lambda: self.case_file(case))], paper=True)
        entries = [(title, lambda t=title, b=body: inspect(t, b)) for _, title, body in case["items"]]
        entries.append((tr("back_to_verdict"), lambda: self.case_verdict(case)))
        self.ask(tr("case") + "   /   " + case["id"], tr("testimony"), case["intro"], entries, paper=True)

    # --- документы ---------------------------------------------------------------------------
    def eleventh_rule(self):
        return next((step for step in NIGHT if step.get("eleventh")), None)

    def rules_page(self, page, done):
        """Инструкция: 2 листа по 5 правил; третий лист (11-е правило) — после его находки."""
        rules = STORY["rules"]
        eleventh = self.eleventh_rule()
        if page < 2:
            lines = rules[page * 5:page * 5 + 5]
            body = "\n\n".join(f"{page * 5 + i + 1:02}    {s}" for i, s in enumerate(lines))
        else:
            body = self.record.narration(eleventh)
        known = eleventh is not None and self.record.passed(eleventh["id"])
        if page == 0 or (page == 1 and known):
            options = [(tr("next_sheet"), lambda: self.rules_page(page + 1, done))]
        else:
            options = [(tr("close_instruction"), done)]
        self.ask(tr("instruction", n=page + 1), tr("rules_title"), body, options, True, paper=True, hand=page == 2)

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
    def story_dialog(self, error=False):
        record = self.record
        step = record.step
        if self.open_closeup(step):
            return
        if step.get("reel"):
            self.open_reel()
            return
        if step.get("watch"):
            def begin():
                self.walk()
                self.watch.start()
            self.ask(record.chapter[1] + "   /   " + record.chapter[2].upper(), step["title"],
                     record.narration(step), [(tr("hour_begin"), begin)], paper=True)
            return
        if step.get("rules"):
            self.ask(tr("folder"), step["title"], step["body"],
                     [(tr("unfold"), lambda: self.rules_page(0, self.advance))], paper=True)
            return
        if "puzzle" in step:
            self.sequence = []
            self.puzzle()
            return
        text = record.narration(step)
        if step.get("voice") and not error:
            name = step["voice"] if isinstance(step["voice"], str) else "voice-" + str(record.index)
            self.audio.voice(name, text, tr("speaker_" + step.get("speaker", "dispatcher")))

        def choose(i):
            if "correct" in step and step["correct"] != i:
                self.audio.play("static", .55)
                self.story_dialog(True)
            else:
                self.advance(i)
        options = [(label, lambda i=i: choose(i)) for i, label in enumerate(step["opts"])]
        if not options:
            options = [(tr("record_button"), self.advance)]
        if step.get("voice") or step.get("line"):
            channel = tr("phone_line") if step.get("line") == "phone" else tr("radio_channel")
        else:
            channel = record.chapter[2].upper()
        eleventh = bool(step.get("eleventh"))
        if eleventh:
            self.site.lights.flicker("G", 1.6, .9)
            self.audio.play("whisper", .5)
        self.ask(record.chapter[1] + "   /   " + channel, step["title"],
                 (step.get("hint", "") + "\n\n" if error else "") + text, options,
                 paper=step["st"] in ("log", "rules", "manifest"), typewriter=eleventh, hand=eleventh)

    def open_closeup(self, step):
        """Шаг с полем "closeup": сначала задание крупным планом, потом запись/выбор."""
        spec = step.get("closeup")
        if not spec or not self.closeup.available or getattr(self, "closeup_passed", None) == step["id"]:
            return False
        spec = dict(spec)
        kind = spec.pop("kind")

        def done():
            self.closeup_passed = step["id"]
            if "puzzle" in step:
                self.advance()
            else:
                self.story_dialog()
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
            case = self.record.case
            self.ask(tr("investigation") + "   /   " + case["id"], case["title"],
                     case["intro"] + "\n\n" + tr("investigation_body"), [(tr("open_case"), self.walk)])
        elif upcoming.get("bell"):
            self.audio.play("bell")
            self.tell(tr("call"), 5)
        if replies:
            self.tell(replies[i], 8)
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
        account = tr("escaped_account") if escaped else self.record.narration(self.record.step)
        self.page("survive")
        self.ui.dialog(tr("blind_zone"), tr("steps_fade"), account,
                       [(tr("catch_breath"), lambda: self.advance(note=account))])

    def show_ending(self):
        key = ending(self.record.flags)
        title, subtitle, text = STORY["endings"][key]
        self.audio.stop_voice()
        self.audio.stop_all_loops()
        self.page("ending")
        self.audio.play("dawn")
        number = ENDING_ORDER.index(key) + 1
        self.ui.dialog(tr("ending_kind", name=subtitle.upper()), title,
                       text + "\n\n" + tr("ending_footer", n=number), [(tr("to_menu"), self.menu)])
