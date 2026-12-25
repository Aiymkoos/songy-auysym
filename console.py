"""Пульт видеонаблюдения и катушечный магнитофон.

Console — «примесь» к главному классу LastShift.

Пульт: 4 канала (1–4), стоп-кадр (пробел), сравнение с эталонным кадром
23:40 (R) и отметка фигуры на изображении. Прицел идёт за мышью (или за стрелками);
отмечают щелчком, клавишей E или кнопкой «Зафиксировать».
Попадание проверяется по проекции фигуры камерой: от ног до головы.

Магнитофон: запись «последней минуты» — нужно поставить срез после
третьего удара кольца и до чужого голоса.
"""
from panda3d.core import Point2, Point3, Vec3

from i18n import tr
from night import SITE, STORY

VIDEO_RECT = (-1.64, .85, -.67, .70)     # левый, правый, нижний, верхний край картинки на пульте
RETICLE_START = (-1.45, .48)              # прицел в углу кадра
HIT_WIDTH = .1
SCAN_MEMORY = 4.0                         # с: навели на фигуру и повели мышь к кнопке — всё ещё попадание


class Console:
    # --- видеонаблюдение -------------------------------------------------------------
    def select_feed(self, idx):
        self.channel = idx
        self.frozen = False
        self.audio.play("static", .32)
        self.reference_view = False
        self.feed_notice = ""
        self.scan_x, self.scan_z = RETICLE_START
        self.scan_mouse = self.scan_seen = None
        self.page("cctv")
        self.ui.cameras()

    def still(self):
        if self.mode == "reel":
            self.transport(not self.reel_playing)
            return
        if self.mode == "cctv" and not self.reference_view:
            self.frozen = not self.frozen
            self.page("cctv")
            self.ui.cameras()

    def compare_feed(self):
        if self.mode != "cctv" or not self.site.reference[self.channel]:
            return
        self.reference_view = not self.reference_view
        self.feed_notice = ""
        self.page("cctv")
        self.ui.cameras()

    def to_video(self, coords):
        """Координаты линзы камеры (-1..1) в координаты картинки на пульте."""
        left, right, bottom, top = VIDEO_RECT
        return (left + (coords.x + 1) / 2 * (right - left), bottom + (coords.y + 1) / 2 * (top - bottom))

    def figure_on_screen(self):
        """Центр фигуры на картинке пульта и её вертикальные границы (ноги, голова)."""
        self.site.ghost(self.channel)
        cam = self.site.feed_cams[self.channel]
        lens = cam.node().getLens()
        base = self.site.visitor.getPos(self.render)
        marks = []
        for height in (0.0, 1.0, 1.95):
            coords = Point2()
            if not lens.project(cam.getRelativePoint(self.render, Point3(base + Vec3(0, 0, height))), coords):
                return None
            marks.append(self.to_video(coords))
        (_, feet), (x, z), (_, head) = marks
        return x, z, feet, head

    def on_figure(self):
        """Стоит ли прицел на фигуре."""
        figure = self.figure_on_screen()
        return bool(figure and abs(self.scan_x - figure[0]) < HIT_WIDTH
                    and figure[2] - .03 < self.scan_z < figure[3] + .03)

    def pointer(self):
        """Мышь в координатах интерфейса; None — её нет в окне."""
        watcher = self.mouseWatcherNode
        if not (watcher and watcher.hasMouse()):
            return None
        mouse, scale = watcher.getMouse(), self.ui.root.getSx()
        return mouse.x * self.getAspectRatio() / scale, mouse.y / scale

    def scan_tick(self, dt):
        """Прицел идёт за мышью; без мыши его двигают стрелками."""
        if self.reference_view or self.record.step.get("ghost") != self.channel:
            return
        keys = self.keys
        left, right, bottom, top = VIDEO_RECT
        mouse = self.pointer()
        if mouse and mouse != self.scan_mouse and left < mouse[0] < right and bottom < mouse[1] < top:
            self.scan_x, self.scan_z = mouse
        self.scan_mouse = mouse
        self.scan_x = max(left + .04, min(right - .03, self.scan_x + dt * (keys.get("arrow_right", 0) - keys.get("arrow_left", 0))))
        self.scan_z = max(bottom + .03, min(top - .03, self.scan_z + dt * (keys.get("arrow_up", 0) - keys.get("arrow_down", 0))))
        if getattr(self.ui, "reticle", None) and not self.ui.reticle.isEmpty():
            self.ui.reticle.setPos(self.scan_x, -.015, self.scan_z)
        if self.on_figure():
            self.scan_seen = self.elapsed

    def mark_mouse(self):
        mouse = self.pointer()
        if not mouse:
            return
        x, z = mouse
        if self.mode == "reel":
            if -1.44 <= x <= 1.44 and -.15 < z < .34:
                self.transport(False)
                self.seek_reel((x + 1.44) / 2.88 * self.reel["duration"])
            return
        if self.mode == "photo":
            self.photo.shoot()
            return
        if self.mode != "cctv" or self.reference_view or self.record.step.get("ghost") != self.channel:
            return
        left, right, bottom, top = VIDEO_RECT
        if left < x < right and bottom < z < top:
            self.scan_x, self.scan_z = x, z
            self.inspect_feed()

    def inspect_feed(self):
        if self.reference_view:
            self.compare_feed()
            return
        record = self.record
        if not record.case and record.step["st"] == "feed" + str(self.channel):
            if record.step.get("ghost") == self.channel:
                recent = self.scan_seen is not None and self.elapsed - self.scan_seen < SCAN_MEMORY
                if not recent and not self.on_figure():
                    self.audio.play("static", .35)
                    self.feed_notice = tr("frames_match")
                    if self.ui.scan_hint:
                        self.ui.put(self.ui.scan_hint, self.feed_notice)
                    return
            self.story_dialog()
        else:
            self.tell(tr("feed_" + str(self.channel)), 5)

    # --- магнитофон ----------------------------------------------------------------------
    def open_reel(self):
        self.page("reel")
        self.reel_head = 0.
        self.ui.tape()
        self.transport(True)

    def transport(self, playing):
        sound = self.audio.local("original-reel")
        sound.stop()
        self.reel_playing = playing
        if playing:
            self.ui.tape_feedback.setText(self.ui.tape_instruction)
            if self.reel_head >= self.reel["duration"] - .02:
                self.reel_head = 0.
            sound.setTime(self.reel_head)
            sound.setVolume(.88 * self.audio.master)
            sound.play()

    def seek_reel(self, time):
        self.reel_head = max(0., min(self.reel["duration"], time))
        self.ui.tape_feedback.setText(self.ui.tape_instruction)

    def splice(self):
        self.transport(False)
        start, end = self.reel["cut"]
        if start <= self.reel_head <= end:
            self.advance(self.record.step["correct"])
        else:
            self.ui.tape_feedback.setText(tr("too_early") if self.reel_head < start else tr("too_late"))

    def reel_tick(self, dt):
        direction = int(self.keys.get("arrow_right", False)) - int(self.keys.get("arrow_left", False))
        sound = self.audio.local("original-reel")
        if direction:
            if self.reel_playing:
                self.transport(False)
            self.seek_reel(self.reel_head + direction * dt * 2.8)
        elif self.reel_playing:
            # Позиция берётся у самого звука, чтобы курсор не отставал от него.
            if sound.status() == sound.PLAYING and sound.length() > 0:
                self.reel_head = sound.getTime()
            else:
                self.reel_head += dt
        length = self.reel["duration"]
        self.reel_head = max(0., min(length, self.reel_head))
        if self.reel_head >= length - .01 and self.reel_playing:
            self.transport(False)
            self.reel_head = length
        self.ui.tape_cursor.setX(-1.44 + 2.88 * self.reel_head / length)
        caption = tr("tape_hiss")
        if .90 <= self.reel_head < 1.38:
            caption = tr("seal_click")
        for i, t in enumerate(self.reel["strikes"], 1):
            if t <= self.reel_head < t + .47:
                caption = tr("ring_strike", n=i)
        if self.reel["voice"] <= self.reel_head < length - .45:
            caption = tr("voice_says", phrase=STORY["reelPhrase"].rstrip("."))
        self.ui.tape_time.setText(tr("tape_time", time=f"{self.reel_head:05.2f}", caption=caption))
