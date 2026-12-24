"""Интерфейс на DirectGUI: меню, диалоги, HUD, план, пульт CCTV, магнитофон.

Каждый экран строится заново в слое self.layer, а clear() удаляет его
целиком — так не остаётся «висящих» кнопок. Координаты — в системе
aspect2d (высота экрана от -1 до 1); корневой узел масштабируется так,
чтобы раскладка 16:9 помещалась и в более узкие окна.
"""
import math

from direct.gui.DirectGui import DirectButton, DirectFrame
import math

from panda3d.core import CardMaker, LineSegs, PNMImage, Point2, Point3, TextNode, Texture, TransparencyAttrib

import i18n
from i18n import tr
from night import ROOT, SITE
from world import filename

INK = (.045, .047, .053, 1)
SLATE = (.096, .100, .110, 1)
STEEL = (.68, .77, .84, 1)
PAPER = (.91, .91, .82, 1)
FADE = (.69, .70, .69, 1)
AMBER = (.99, .68, .32, 1)
BLOOD = (.86, .22, .16, 1)
ALERT = (1., .45, .33, 1)
PLATE = (.006, .013, .014, .68)      # подложка под текст поверх 3D-сцены
PLATE_MARGIN = (.45, .45, .22, .16)     # поля подложки: слева, справа, снизу, сверху


class Display:
    def __init__(self, app):
        self.app = app
        self.root = app.aspect2d.attachNewNode("console layout")
        self.layer = self.root.attachNewNode("page")
        self.buttons = []          # действия для цифровых клавиш 1–9
        self.quick = None          # действие для E/Enter, если вариант один
        self.body = self.header = self.hint = self.sub = None
        self.act = None            # крупная подсказка «какую клавишу нажать сейчас»
        self.veil = None           # затемнение вступления
        self.finder = None         # что показывает видоискатель: (улика в рамке, сообщение)
        self.stamina = None
        self.reveal_text = None
        self.card = None
        self.marker = None
        self.watch_status = None
        self.signal = None
        self.card_back = None
        self.soft = self.soft_texture()
        self.button_nodes = []
        self.frames = []
        self.resize()

    def resize(self):
        self.root.setScale(min(1, self.app.getAspectRatio() / 1.777))

    def clear(self):
        for button in self.button_nodes:
            button.destroy()
        for frame in self.frames:
            frame.destroy()
        self.frames = []
        self.button_nodes = []
        self.layer.removeNode()
        self.layer = self.root.attachNewNode("page")
        self.buttons = []
        self.quick = None
        self.app.video = None
        self.body = self.header = self.hint = self.sub = self.stamina = self.act = self.veil = None
        self.reveal_text = None
        self.card = None
        self.marker = None
        self.watch_status = None
        self.signal = None
        self.card_back = None

    # --- примитивы --------------------------------------------------------------
    def rect(self, x, z, w, h, color):
        frame = DirectFrame(parent=self.layer, frameColor=color, frameSize=(0, w, -h, 0), pos=(x, 0, z),
                            relief="flat", state="disabled")
        frame.setTransparency(TransparencyAttrib.MAlpha)
        self.frames.append(frame)
        return frame

    def line(self, x, z, w, color=STEEL):
        return self.rect(x, z, w, .006, color)

    def text(self, s, x, z, size=.055, color=PAPER, bold=False, wrap=None, align=TextNode.ALeft,
             mono=False, name="type", font=None):
        node = TextNode(name)
        node.setFont(font or (self.app.font_m if mono else self.app.font_b if bold else self.app.font))
        node.setText(s)
        node.setTextColor(*color)
        node.setAlign(align)
        if wrap:
            node.setWordwrap(wrap / size)
        path = self.layer.attachNewNode(node)
        path.setScale(size)
        path.setPos(x, -.015, z)
        return node

    def plated(self, *args, **kw):
        """Текст поверх 3D-сцены: с тенью и тёмной подложкой по размеру строки (менять через put)."""
        node = self.text(*args, **kw)
        node.setShadow(.045, .045)
        node.setShadowColor(0, 0, 0, .85)
        node.setCardAsMargin(*PLATE_MARGIN)
        node.setCardDecal(True)
        return node

    @staticmethod
    def put(node, value):
        """Меняет строку plated(); у пустой строки подложки нет."""
        if node is None or node.getText() == value:
            return
        node.setText(value)
        if value:
            node.setCardAsMargin(*PLATE_MARGIN)     # clearCard() убирает и поля: без этого подложка не вернётся
            node.setCardColor(*PLATE)
        else:
            node.clearCard()

    @staticmethod
    def soft_texture():
        """Пятно с мягкими краями — подложка карточки главы."""
        image = PNMImage(64, 32, 4)
        image.fill(PLATE[0], PLATE[1], PLATE[2])
        for i in range(64):
            for j in range(32):
                x, y = min(i, 63 - i) / 20, min(j, 31 - j) / 9
                x, y = min(1.0, x), min(1.0, y)
                image.setAlpha(i, j, x * x * (3 - 2 * x) * y * y * (3 - 2 * y))
        texture = Texture("soft plate")
        texture.load(image)
        return texture

    def btn(self, label, x, z, w, callback, hot=True, h=.102):
        button = DirectButton(parent=self.layer, pos=(x, 0, z), relief="flat", pressEffect=0,
                              frameSize=(0, w, -h, 0), frameColor=SLATE,
                              text=(label, label, label, label), text_font=self.app.font_b,
                              text_align=TextNode.ALeft, text_scale=.042, text_pos=(.055, -h * .64),
                              text_fg=PAPER, text1_fg=AMBER, text2_fg=STEEL,
                              rolloverSound=None, clickSound=None, command=callback)
        self.button_nodes.append(button)
        if hot:
            self.buttons.append(callback)
        return button

    def shade(self, alpha=.78):
        self.rect(-4, 2.5, 8, 5, (.008, .018, .019, alpha))

    def footer(self, s):
        self.line(-1.59, -.84, 3.18, (.38, .37, .36, 1))
        self.text(s, -1.59, -.915, .036, FADE, mono=True)

    # --- главное меню -------------------------------------------------------------
    def link(self, label, x, z, size, callback, hot=True, w=2.2, font=None):
        """Пункт меню без рамки: просто строка текста, при наведении — тёплая."""
        font = font or self.app.font
        button = DirectButton(parent=self.layer, pos=(x, 0, z), relief="flat", pressEffect=0,
                              frameColor=(0, 0, 0, 0), frameSize=(-.04, w, -size * .38, size * .98),
                              text=(label, label, label, label), text_font=font, text_align=TextNode.ALeft,
                              text_scale=size, text_pos=(0, 0), text_fg=PAPER, text1_fg=AMBER, text2_fg=AMBER,
                              rolloverSound=None, clickSound=None, command=callback)
        self.button_nodes.append(button)
        if hot:
            self.buttons.append(callback)
        return button

    def menu(self, saved):
        """Главный экран: живая камера в коридоре поста, в конце коридора кто-то стоит."""
        app = self.app
        # Тёмная вуаль слева — сплошная у края, прозрачная к середине кадра.
        for i in range(22):
            self.rect(-1.78 + i * .075, 1., .08, 2., (.005, .008, .009, .88 * (1 - i / 22) ** 1.6))
        self.rect(-1.78, 1., 3.56, .16, (0, 0, 0, .55))
        self.rect(-1.78, -.84, 3.56, .16, (0, 0, 0, .55))
        # Шапка в виде штампа архивного дела.
        self.text(tr("menu_tag"), -1.58, .84, .04, FADE, mono=True)
        self.rect(-1.58, .775, .012, .26, BLOOD)
        self.text("СОҢҒЫ", -1.52, .6, .215, PAPER, True)
        self.text("АУЫСЫМ", -1.52, .39, .215, PAPER, True)
        self.text(tr("menu_subtitle"), -1.5, .14, .07, AMBER, font=app.font_hand)
        self.text(tr("menu_blurb"), -1.5, .005, .043, FADE, font=app.font_hand)
        top = -.3
        entries = []
        if saved and not saved.finished:
            entries.append((tr("continue"), app.resume_save))
        entries.append((tr("start"), app.request_new))
        entries.append((tr("short"), app.new_short))
        entries.append((tr("settings"), lambda: app.settings_page(back=app.menu)))
        entries.append((tr("quit"), app.quit))
        for i, (label, fn) in enumerate(entries):
            self.text(f"{i + 1:02}", -1.55, top - .005, .033, BLOOD, mono=True)
            self.link(label, -1.42, top, .066, fn, w=1.5)
            top -= .125 if len(entries) < 5 else .112
        name = i18n.LANGUAGE_NAMES[i18n.current]
        self.link(name, 1.14, .9, .045, app.toggle_language, False, w=.64, font=app.font_m)
        self.text(tr("menu_footer"), -1.58, -.915, .036, FADE, mono=True)
        # Таймкод камеры наблюдения.
        self.menu_rec = self.text("•", 1.18, -.89, .04, BLOOD, mono=True)
        self.menu_clock = self.text("КАМ-05   23:40:00", 1.27, -.9, .037, PAPER, mono=True)

    def menu_tick(self, t):
        """Мигающая точка записи и бегущее время."""
        if getattr(self, "menu_clock", None):
            seconds = int(t)
            self.menu_clock.setText(f"КАМ-05   23:40:{seconds % 60:02d}")
            self.menu_rec.setTextColor(*(BLOOD if (t * 1.2) % 1 < .6 else (.2, .05, .04, 1)))

    # --- вступление -----------------------------------------------------------------
    def picture(self, name, x, z, w, h, cell=None):
        """Картинка из assets/<name>.png; cell — (u0, v0, u1, v1) для листа с несколькими рисунками."""
        maker = CardMaker("picture " + name)
        maker.setFrame(x, x + w, z - h, z)
        if cell:
            maker.setUvRange((cell[0], cell[1]), (cell[2], cell[3]))
        node = self.layer.attachNewNode(maker.generate())
        texture = self.app.loader.loadTexture(filename(ROOT / "assets" / (name + ".png")))
        texture.setMinfilter(Texture.FTLinearMipmapLinear)
        texture.setAnisotropicDegree(4)
        node.setTexture(texture)
        node.setTransparency(TransparencyAttrib.MAlpha)
        node.setPos(0, -.01, 0)
        return node

    def intro(self, line, picture, index, total, speaker="", options=None):
        """Кадр сцены: чёрные поля, крупная строка, счётчик кадров; options — ответы вместо пропуска."""
        self.clear()
        if picture:
            self.rect(-3, 1.2, 6, 2.4, (0, 0, 0, .55))
            self.picture(picture, -1.12, .72, 2.24, 1.28)
        self.rect(-3, 1.2, 6, .36, (0, 0, 0, 1))
        stacked = bool(options) and (len(options) > 2 or max(len(label) for label, _ in options) > 30)
        top = (-.44 + .13 * (len(options) - 2) if stacked else -.49) if options else -.62
        self.rect(-3, top, 6, 1.2, (0, 0, 0, 1))
        self.text(line, 0, top - (.155 if options else .135), .078, PAPER, True, align=TextNode.ACenter, wrap=3.2)
        if speaker:
            self.text(speaker, 0, top - .055, .036, AMBER, align=TextNode.ACenter, mono=True)
        if options:
            for i, (label, act) in enumerate(options):
                if stacked:
                    self.btn(f"{i + 1}   {label}", -1.3, -.86 + (len(options) - 1 - i) * .13, 2.6, act, h=.115)
                else:
                    self.btn(f"{i + 1}   {label}", -1.6 + i * 1.63, -.76, 1.57, act, h=.12)
        else:
            self.text("[ E ]   " + tr("skip"), 1.68, .9, .036, FADE, align=TextNode.ARight, mono=True)
        for i in range(total if total > 1 else 0):
            self.rect(-1.68 + i * .075, .925, .055, .008, AMBER if i <= index else (.3, .3, .31, 1))
        self.veil = self.rect(-3, .84, 6, 1.46, (0, 0, 0, 1))
        self.quick = None if options else self.app.intro.skip

    def ending(self, title, subtitle, footer, back, story):
        """Титр финала поверх последнего кадра."""
        self.rect(-3, 1.2, 6, 2.4, (0, 0, 0, .5))
        self.text("06:00   /   " + subtitle.upper(), 0, .3, .045, AMBER, align=TextNode.ACenter, mono=True)
        self.text(title, 0, .06, .2, PAPER, True, align=TextNode.ACenter)
        self.text(footer, 0, -.1, .045, FADE, align=TextNode.ACenter, mono=True)
        self.btn("1   " + back[0], -.62, -.5, 1.24, back[1], h=.12)
        self.btn("2   " + story[0], -.62, -.64, 1.24, story[1], h=.12)
        self.quick = back[1]

    def curtain(self, dark):
        """Затемнение кадра на склейке: 0 — видно, 1 — черно."""
        if self.veil:
            self.veil["frameColor"] = (0, 0, 0, dark)

    # --- фотоаппарат и стол с уликами -------------------------------------------------
    def viewfinder(self, title, number, total):
        """Видоискатель: чёрные поля, уголки рамки, счётчик снимков."""
        for x, z, w, h in ((-3, 1.2, 6, .36), (-3, -.8, 6, .6), (-3, 1.2, 1.55, 2.4), (1.45, 1.2, 1.55, 2.4)):
            self.rect(x, z, w, h, (0, 0, 0, .94))
        self.brackets, self.finder = [], None
        for sx in (-1, 1):
            for sz in (-1, 1):
                x, z = sx * .3, sz * .3
                self.brackets.append(self.rect(min(x, x - sx * .11), z + .004, .11, .009, FADE))
                self.brackets.append(self.rect(x - .0045, max(z, z - sz * .11), .009, .11, FADE))
        self.text(title.upper(), -1.4, .88, .042, STEEL, mono=True)
        self.text(f"{number} / {total}", 1.4, .88, .042, AMBER, align=TextNode.ARight, mono=True)
        self.sub = self.text("", 0, -.9, .05, PAPER, align=TextNode.ACenter)

    def focus(self, framed, message=None):
        """Рамка желтеет, когда улика в середине кадра."""
        shown = self.finder
        if shown == (framed, message) or (shown and shown[1] and not message and not framed):
            return                          # «мимо» остаётся на экране, пока рамку не подведут
        self.finder = framed, message
        for part in self.brackets:
            part["frameColor"] = AMBER if framed else FADE
        self.sub.setText(message or tr("photo_shoot" if framed else "photo_aim"))

    def polaroid(self, texture, caption, x, z, width, tilt=0.0):
        """Карточка моментального снимка; x, z — середина верхнего края."""
        node = self.layer.attachNewNode("polaroid")
        edge, side = width * .06, width * .88
        height = side + width * .3
        for name, frame, color in (("shadow", (-width / 2 + .02, width / 2 + .025, -height - .025, -.02), (0, 0, 0, .55)),
                                   ("card", (-width / 2, width / 2, -height, 0), (.88, .86, .79, 1)),
                                   ("photo", (-side / 2, side / 2, -edge - side, -edge), (1, 1, 1, 1) if texture else (.09, .09, .1, 1))):
            maker = CardMaker(name)
            maker.setFrame(*frame)
            card = node.attachNewNode(maker.generate())
            card.setColor(*color)
            card.setTransparency(TransparencyAttrib.MAlpha)
            if name == "photo" and texture:
                card.setTexture(texture)
        self.text(caption, 0, -edge - side - width * .105, width * .075, (.1, .1, .16, 1), wrap=side,
                  align=TextNode.ACenter, font=self.app.font_hand)
        self.layer.getChild(self.layer.getNumChildren() - 1).reparentTo(node)        # подпись наклоняется вместе с карточкой
        node.setPos(x, 0, z)
        node.setR(tilt)
        return node

    def printed(self, texture, caption):
        """Вспышка — и готовая карточка поверх видоискателя."""
        self.rect(-3, 1.2, 6, 2.4, (0, 0, 0, .6))
        self.polaroid(texture, caption, 0, .72, 1.06, -2.5)
        self.sub.setText("")

    def verdict(self, title, question, cards, answers, error=""):
        """Стол с уликами: три снимка, один вопрос, три ответа."""
        self.shade(.9)
        self.text(title.upper(), -1.62, .9, .042, STEEL, mono=True)
        for i, (texture, caption) in enumerate(cards):
            self.polaroid(texture, caption, -1.06 + 1.06 * i, .84, .84, (-2.2, 1.1, -1.4)[i % 3])
        if error:
            self.text(error, 0, -.315, .045, ALERT, align=TextNode.ACenter)
        self.text(question, 0, -.42, .068, PAPER, True, align=TextNode.ACenter, wrap=3.2)
        for i, (label, act) in enumerate(answers):
            self.btn(f"{i + 1}   {label}", -1.3, -.5 - i * .13, 2.6, act, h=.115)

    # --- лист правил ----------------------------------------------------------------
    def rules(self, lines, option):
        """Десять правил на одном листе: рисунок и короткая строка."""
        self.shade()
        printed, accent = (.12, .13, .14, 1), (.48, .12, .09, 1)
        self.rect(-1.56, .905, 3.18, 1.84, (.32, .29, .23, 1))
        self.rect(-1.59, .93, 3.18, 1.84, (.84, .81, .69, 1))
        self.rect(-1.59, .93, .018, 1.84, accent)
        self.text(tr("rules_title"), -1.47, .775, .088, printed, True)
        self.text(tr("rules_margin"), 1.5, .785, .056, accent, align=TextNode.ARight, font=self.app.font_hand)
        self.line(-1.47, .715, 2.97, (.27, .27, .27, 1))
        for i, line in enumerate(lines):
            x, z = -1.49 + i // 5 * 1.52, .685 - i % 5 * .278
            u, v = i % 5 / 5, 1 - i // 5 / 2
            self.picture("rules", x, z, .355, .266, (u, v - .5, u + .2, v))
            self.text(f"{i + 1:02}", x + .39, z - .085, .036, accent, mono=True)
            self.text(line, x + .47, z - .092, .054, printed, True, wrap=1.0)
        self.btn("1   " + option[0], -1.47, -.765, 2.97, option[1], h=.097)
        self.quick = option[1]

    # --- окно диалога/документа ------------------------------------------------------
    def dialog(self, kind, title, body, options, small=False, paper=False, typewriter=False, hand=False):
        self.shade()
        stock = (.84, .81, .69, 1) if paper else INK
        printed = (.13, .13, .14, 1) if paper else PAPER
        accent = (.48, .19, .105, 1) if paper else STEEL
        if paper:
            self.rect(-1.29, .815, 2.64, 1.66, (.32, .29, .23, 1))
        self.rect(-1.32, .84, 2.64, 1.66, stock)
        self.rect(-1.32, .84, .018, 1.66, accent)
        if paper:
            self.text(tr("form_tag"), 1.18, .69, .036, accent, align=TextNode.ARight, mono=True)
            for i in range(3):
                self.rect(-1.29, .55 - i * .49, .029, .029, INK)
        self.text(kind, -1.18, .688, .042, accent, mono=True)
        self.text(title, -1.18, .49, .091, printed, True, wrap=2.37)
        self.line(-1.18, .405, 2.36, (.31, .30, .30, 1))
        size = .047 if small else .057
        font = self.app.font_hand if hand else None
        if hand:
            printed = (.35, .07, .05, 1) if paper else AMBER
            size = .062
        self.body = self.text("" if typewriter else body, -1.18, .287, size, printed, wrap=2.33, font=font)
        if typewriter:
            self.reveal_text = [body, 0.0]
        for i, (label, fn) in enumerate(options):
            self.btn(str(i + 1) + "   " + label, -1.18, -.68 + (len(options) - 1 - i) * .119, 2.36, fn, h=.097)
        if len(options) == 1:
            self.quick = options[0][1]

    def reveal(self, dt):
        """Посимвольное появление текста (11-е правило)."""
        if not self.reveal_text or not self.body:
            return
        full, shown = self.reveal_text
        shown = min(len(full), shown + dt * 38.0)
        self.reveal_text[1] = shown
        self.body.setText(full[:int(shown)])
        if shown >= len(full):
            self.reveal_text = None

    # --- экран обхода ----------------------------------------------------------------
    def show_keys(self, visible):
        for node in getattr(self, "keybar", []):
            if isinstance(node, TextNode):
                node.setText(tr("hud_keys") if visible else "")
            elif node is not None:
                node.show() if visible else node.hide()

    def hud(self):
        self.rect(-1.75, .96, 1.71, .265, (.018, .036, .037, .86))
        self.rect(-1.75, .96, .015, .265, AMBER)
        self.header = self.text("", -1.68, .87, .04, STEEL, mono=True)
        self.body = self.text("", -1.68, .775, .046, PAPER, wrap=1.56)
        self.text("·", 0, -.017, .068, PAPER, align=TextNode.ACenter)
        self.hint = self.plated("", 0, -.60, .051, AMBER, True, align=TextNode.ACenter)
        self.sub = self.plated("", 0, -.725, .052, PAPER, wrap=2.7, align=TextNode.ACenter)
        self.act = self.plated("", 0, -.44, .068, AMBER, True, align=TextNode.ACenter)
        self.stamina = self.rect(-.2, -.09, .4, .008, (.85, .87, .8, .55))
        self.stamina.hide()
        # Подсказка по клавишам нужна только в начале смены, потом экран чистый.
        self.keybar = [self.rect(-1.77, -.89, 3.54, .12, (.02, .04, .04, .85)),
                       self.text(tr("hud_keys"), -1.67, -.957, .036, FADE, mono=True)]
        # Карточка главы (появляется при смене главы) и маркер цели.
        back = CardMaker("card back")
        back.setFrame(-1.5, 1.5, .04, .66)
        self.card_back = self.layer.attachNewNode(back.generate())
        self.card_back.setTexture(self.soft)
        self.card_back.setTransparency(TransparencyAttrib.MAlpha)
        self.card_back.hide()
        self.card = [self.text("", 0, .44, .05, AMBER, mono=True, align=TextNode.ACenter),
                     self.text("", 0, .3, .11, PAPER, True, align=TextNode.ACenter),
                     self.text("", 0, .18, .047, PAPER, align=TextNode.ACenter, wrap=2.5)]
        marker = TextNode("objective marker")
        marker.setFont(self.app.font_m)         # в основном шрифте нет стрелок
        marker.setAlign(TextNode.ACenter)
        marker.setTextColor(*AMBER)
        marker.setShadow(.05, .05)
        marker.setShadowColor(0, 0, 0, .8)
        self.marker = self.layer.attachNewNode(marker)
        self.marker.setScale(.042)

    def show_stamina(self, value, winded):
        if not self.stamina:
            return
        if value >= .999:
            self.stamina.hide()
            return
        self.stamina.show()
        self.stamina.setScale(max(.02, value), 1, 1)
        self.stamina["frameColor"] = BLOOD if winded else (.85, .87, .8, .55)

    def show_card(self, text, remaining):
        """Плавно показывает и гасит карточку главы."""
        if not self.card:
            return
        if not text or remaining <= 0:
            for node in self.card:
                node.setText("")
            self.card_back.hide()
            return
        alpha = max(0.0, min(1.0, remaining / 1.5, (6.0 - remaining) / .8))
        for node, value, color in zip(self.card, text, (AMBER, PAPER, PAPER)):
            node.setText(value)
            node.setTextColor(color[0], color[1], color[2], alpha)
        self.card_back.show()
        self.card_back.setAlphaScale(.8 * alpha)

    def show_marker(self, marker):
        """Ромб над целью с расстоянием; если цель вне экрана — стрелка у края."""
        if not self.marker:
            return
        node = self.marker.node()
        if not marker:
            node.setText("")
            return
        relative, label = marker
        lens = self.app.camLens
        film = Point2()
        inside = relative.y > .2 and lens.project(Point3(relative), film) and abs(film.x) < .93 and abs(film.y) < .86
        if inside:
            x, y, glyph = film.x, film.y + .06, "•"
        else:
            angle = math.atan2(relative.z, relative.x if relative.y > 0 or abs(relative.x) > .01 else .01)
            if relative.y <= 0 and abs(relative.x) < .3:
                angle = -math.pi / 2           # цель за спиной — стрелка вниз
            x, y = .9 * math.cos(angle), .8 * math.sin(angle)
            glyph = "→" if abs(x) > abs(y) and x > 0 else "←" if abs(x) > abs(y) else "↑" if y > 0 else "↓"
        aspect = self.app.getAspectRatio()
        scale = self.root.getSx()
        node.setText(glyph + "\n" + label)
        self.marker.setPos(x * aspect / scale, -.016, y / scale)

    def slats(self):
        """Вид изнутри шкафа: тёмная дверца с узкими прорезями."""
        for k in range(19):
            self.rect(-2.2, 1.02 - k * .115, 4.4, .048, (.005, .007, .008, .95))
        self.sub = self.plated("", 0, -.725, .052, PAPER, wrap=2.7, align=TextNode.ACenter)
        self.hint = self.plated("", 0, -.60, .046, FADE, True, align=TextNode.ACenter)
        self.put(self.hint, tr("hiding_leave"))

    # --- план объекта ------------------------------------------------------------------
    def map(self):
        app = self.app
        self.shade()
        self.text(tr("map_title"), -1.58, .76, .10, PAPER, True)
        self.text(tr("map_round", time=app.record.chapter[1]), -1.58, .61, .042, STEEL, mono=True)
        scale = .047

        def xy(x, y):
            return -.57 + x * scale, -.09 + y * .033

        def area(xa, xb, ya, yb, name):
            px, pz = xy(xa, yb)
            self.rect(px, pz, (xb - xa) * scale, (yb - ya) * .033, (.105, .103, .108, 1))
            cx, cz = xy((xa + xb) / 2, (ya + yb) / 2)
            self.text(name, cx, cz - .013, .03, FADE, align=TextNode.ACenter, mono=True, wrap=(xb - xa) * scale)

        area(-22, 23, -2, 2, tr("map_corridor"))
        for key, name, xa, xb, ya, yb, door, side in SITE["rooms"]:
            area(xa, xb, ya, yb, tr("map_basement") if key == "T" else name.upper())
            x, z = xy(door, 2 if side == "north" else -2)
            self.rect(x - .067, z + .011, .134, .022, STEEL)
        self.rect(.62, .58, 1.05, 1.22, INK)
        self.text(tr("map_points"), .70, .47, .042, STEEL, mono=True)
        names = {room[0]: room[1] for room in SITE["rooms"]}
        for i, key in enumerate(app.record.tasks(), 1):
            name, x, y, _, room = SITE["stations"][key]
            px, pz = xy(x, y)
            self.rect(px - .034, pz + .034, .068, .068, AMBER)
            self.text(str(i), px, pz - .020, .045, INK, True, align=TextNode.ACenter)
            z = .31 - (i - 1) * .28
            self.text(f"{i:02}   " + names.get(room, i18n.corridor_name()).upper(), .70, z, .035, AMBER, mono=True)
            self.text(name, .70, z - .075, .050, PAPER, wrap=.90)
        px, pz = xy(app.x, app.y)
        h = math.radians(app.heading)
        v = (-math.sin(h), math.cos(h) * .033 / scale)
        edge = LineSegs()
        edge.setColor(*STEEL)
        edge.setThickness(3)
        for j, (u, w) in enumerate(((0, .061), (-.027, -.024), (0, -.007), (.027, -.024), (0, .061))):
            (edge.moveTo if j == 0 else edge.drawTo)(px + u * v[1] + w * v[0], -.022, pz - u * v[0] + w * v[1])
        self.layer.attachNewNode(edge.create())
        self.text(tr("map_arrow"), -1.58, -.72, .044, STEEL)
        self.btn(tr("map_close"), .98, -.78, .62, app.walk)
        self.text(tr("map_doors"), -1.58, -.88, .04, FADE)

    # --- пульт видеонаблюдения ---------------------------------------------------------
    def cameras(self):
        app = self.app
        i = app.channel
        self.shade()
        from world import card
        app.video = card(self.layer, "live image", (-1.64, .85, -.67, .70))
        app.site.apply_feed(app.video, i)
        if app.reference_view:
            app.video.setTexture(app.site.reference[i], 2)
        self.text(tr("cctv_title"), -1.63, .80, .078, PAPER, True)
        self.text(tr("channels"), .96, .59, .041, STEEL, mono=True)
        for j, (num, name, _, _) in enumerate(SITE["cameras"]):
            self.btn(num + "   " + name, .94, .49 - j * .16, .70, lambda n=j: app.select_feed(n), False)
        if app.reference_view:
            source = tr("source_reference")
        else:
            source = tr("source_frozen") if app.frozen else tr("source_live")
        # Картинка камеры светлая: надписи поверх неё — на тёмной подложке.
        self.put(self.plated("", -1.56, .60, .044, STEEL, mono=True), tr("camera_label", n=i + 1, source=source))
        self.scan_hint = None
        if app.record.step.get("ghost") == i and not app.reference_view:
            self.scan_hint = self.plated("", -.39, -.60, .042, AMBER, True, align=TextNode.ACenter)
            self.put(self.scan_hint, app.feed_notice or tr("mark_figure"))
            self.text("+", app.scan_x, app.scan_z, .078, AMBER, align=TextNode.ACenter, name="reticle")
            self.reticle = self.layer.find("**/reticle")
        if app.site.reference[i]:
            label = tr("to_live") if app.reference_view else tr("to_reference")
            self.btn("R   " + label, .94, -.19, .70, app.compare_feed, False)
        if not app.reference_view:
            self.btn("E   " + tr("fix_frame"), .94, -.31, .70, app.inspect_feed, False)
        self.btn(tr("leave_console"), .94, -.42, .70, app.walk, False)
        if app.watch.active:
            label = "Q   " + (tr("door_closed") if app.site.door_closed else tr("door_open")).capitalize()
            self.btn(label, .94, -.56, .70, app.toggle_door, False)
            self.watch_status = self.text(app.watch.status(), -1.56, -.735, .04, AMBER, mono=True)
            self.signal = self.plated("", -.395, .02, .09, PAPER, True, align=TextNode.ACenter)
            self.act = self.plated("", -.395, -.36, .062, AMBER, True, align=TextNode.ACenter)
        # Звуки и реплики слышны и за пультом — значит, и субтитры нужны.
        self.sub = self.plated("", -.395, -.50, .046, PAPER, wrap=2.1, align=TextNode.ACenter)
        self.footer(tr("cctv_footer"))

    # --- магнитофон ----------------------------------------------------------------------
    def tape(self):
        app = self.app
        self.shade()
        self.rect(-1.60, .83, 3.20, 1.55, INK)
        self.text(tr("lab"), -1.45, .68, .041, STEEL, mono=True)
        self.text(tr("last_minute"), -1.47, .46, .11, PAPER, True)
        self.rect(-1.47, .34, 2.94, .49, (.055, .050, .053, 1))
        trace = LineSegs()
        trace.setThickness(2)
        trace.setColor(*STEEL)
        wave = app.reel["envelope"]
        for i, amp in enumerate(wave):
            x = -1.44 + 2.88 * i / (len(wave) - 1)
            h = .006 + .22 * amp ** .69
            trace.moveTo(x, -.014, .095 - h)
            trace.drawTo(x, -.014, .095 + h)
        self.layer.attachNewNode(trace.create())
        for second in range(0, int(app.reel["duration"]) + 1, 2):
            x = -1.44 + 2.88 * second / app.reel["duration"]
            self.text(f"{second:02d}", x, -.126, .031, FADE, mono=True)
        self.tape_cursor = self.rect(-1.44, .33, .008, .48, AMBER)
        self.tape_time = self.text("", -1.44, -.25, .049, STEEL, mono=True)
        self.tape_instruction = tr("tape_instruction")
        self.tape_feedback = self.text(self.tape_instruction, -1.44, -.393, .052, PAPER, wrap=2.87)
        self.btn(tr("play_pause"), -1.44, -.54, .72, app.still, False)
        self.btn(tr("mark_cut"), -.64, -.54, .94, app.splice, False)
        self.footer(tr("tape_footer"))
