"""The spoken orders: `name = (program, environment, [(order, check)])`. A check gets the test window and looks at the effect, not at what the agent says.
None is for a person to look at the picture. A third value says yes, with the talk key, to the question of the agent.

«a | b» is a person who says something else a moment later. «a || b», with the microphone open, when the computer already works."""

import os
import re
import sys

from platforms.linux.system import volume

from .desk import CALCULATORS, EDITORS, HERE, in_front, moved, page_in_front, screen_width, texts, title, width

# A program that publishes nothing: it is read only from its picture
SILENT = dict(AT_SPI_BUS_ADDRESS="unix:path=/nonexistent", GTK_A11Y="none", QT_ACCESSIBILITY="0")
CLOCK, KWRITE, DOLPHIN = "org.kde.kclock", "org.kde.kwrite", "org.kde.dolphin"
SUM = "add seven plus eight in the calculator and write the result in the text editor"


def fifteen(window):
    return bool(re.search(r"\b15\b", texts(window)))


def cases(desk, language):
    t = desk.t
    clock, notes, folder = ["kclock"], ["kwrite", desk.notes], ["dolphin", "--new-window", str(desk.folder)]
    sheet = ["soffice", f"-env:UserInstallation=file://{desk.root}/lo", "--norestore", "--nologo", "--calc"]
    front = lambda: in_front().get("app_id")
    report, photos = desk.moves / t("report.txt"), desk.moves / t("Photos")

    def names_the_folders(window):
        editor = desk.window_of(EDITORS)
        return editor is not None and all(t(name) in texts(editor) for name in ("Invoices", "Photos"))

    def back_to_google(window):
        return desk.pages() == 2 and "Google" in title(in_front() or window) and page_in_front(window)

    return dict(
        # written is not sent
        chat=(
            *desk.chat("sent", language),
            [
                (t("Send Rosa Medina a hello."), desk.sent("Rosa Medina", t("hello"))),
                (t("Text anybody that I just got here."), desk.sent("", t("got here"))),
            ],
        ),
        chat_enter=(
            *desk.chat("sent2", language, NO_BUTTON="1"),
            [(t("Send Rosa Medina a hello."), desk.sent("Rosa Medina", t("hello"), file="sent2"))],
        ),
        # to check a chat is to open it and to say what it says, also when only its picture can be read
        check_chat=(*desk.chat("sent4", language), [(t("Check the chat with Rosa Medina."), lambda w: desk.says(t("thursday")))]),
        check_blind_chat=(
            *desk.chat("sent5", language, **SILENT),
            [(t("Check the chat with Rosa Medina."), lambda w: desk.says(t("thursday")))],
        ),
        # the chat is open behind another window: the message goes there, and not to another program for messages
        behind=(
            *desk.chat("sent3", language),
            [
                (t("Open the calculator."), lambda w: front() in CALCULATORS),
                (t("Send Rosa Medina a hello."), desk.sent("Rosa Medina", t("hello"), file="sent3")),
            ],
        ),
        # a page that is already open is not opened again, and a browser that the person names is the one that opens it
        tabs=(clock, {}, [(t("Open Google."), page_in_front), (t("Open YouTube."), page_in_front), (t("Open Google."), back_to_google)]),
        named=(
            clock,
            {},
            [
                (t("Open YouTube in Chromium."), lambda w: desk.pages() == 0 and page_in_front(w)),
                # it was already there
                (
                    t("No, not there, open it in Chromium."),
                    lambda w: desk.pages() == 0 and desk.count("chromium") == 1 and page_in_front(w),
                ),
            ],
        ),
        kcalc=(
            ["kcalc"],
            {},
            [
                (t("seven plus eight, hit equals"), fifteen),
                (t("clear everything and add nine plus six"), lambda w: fifteen(w) or "9+6" in texts(w).replace(" ", "")),
            ],
        ),
        kwrite=(
            notes,
            {},
            [(t("open the file menu"), None), (t("new"), lambda w: t("notes") not in title(w) or desk.count(KWRITE) == 2)],
        ),
        write=(
            notes,
            {},
            [
                (
                    t("type buy bread and milk"),
                    lambda w: f"{t('Test list')} {t('buy bread and milk')}".lower() in " ".join(texts(w).lower().split()),
                ),
                (
                    t("delete everything and type call the bank"),
                    lambda w: t("call the bank") in texts(w).lower() and t("Test list") not in texts(w),
                ),
            ],
        ),
        dolphin=(folder, {}, [(t("open the Invoices folder"), lambda w: title(w).startswith(t("Invoices")))]),
        right=(folder, {}, [(t("right click the Invoices folder and choose properties"), lambda w: desk.count(DOLPHIN) == 2)]),
        drag=(
            ["dolphin", "--new-window", str(desk.moves)],
            {},
            [(t("drag report to the Photos folder"), lambda w: os.listdir(photos) == [report.name] and not report.exists())],
        ),
        dialog=(
            notes,
            {},
            [
                (t("open the settings menu"), None),
                (t("configure keyboard shortcuts"), lambda w: desk.count(KWRITE) == 2),
                (t("close that little window"), lambda w: desk.count(KWRITE) == 1 and bool(title(w))),
            ],
        ),
        menu=(
            notes,
            {},
            [(t("open the settings menu and choose configure keyboard shortcuts"), lambda w: desk.count(KWRITE) == 2)],
        ),
        then=(
            clock,
            {},
            [(t("open the calculator and add seven plus eight"), lambda w: front() in CALCULATORS and fifteen(in_front()))],
        ),
        # any window, not only the active one
        arrange=(
            clock,
            {},
            [
                (t("open the calculator"), lambda w: front() in CALCULATORS),
                (t("make this window half of the screen"), lambda w: width(in_front()) < screen_width() * 0.52),
                (
                    t("send the calculator to the next workspace"),
                    lambda w: desk.space_of(CALCULATORS) not in (None, desk.space_of((CLOCK,))),
                ),
                (t("close the clock"), lambda w: not desk.count(CLOCK)),
            ],
        ),
        # closing a terminal asks first
        private=(
            ["kitty", "--config=NONE", "-o", "confirm_os_window_close=0", "sleep", "90"],
            {},
            [(t("close the terminal"), lambda w: not desk.count("kitty"), "yes")],
        ),
        # one order that crosses two programs
        across=(notes, {}, [(t(SUM), lambda w: fifteen(w) and t("Test list") in texts(w))]),
        # said while it works, with the microphone open: another order leaves that one, and talk with somebody else changes nothing
        change=(
            clock,
            {},
            [
                (t(SUM) + " || " + t("Open Google."), page_in_front),
                (
                    t(SUM) + " || " + t("open the text editor and write that there is a meeting tomorrow at nine"),
                    lambda w: t("meeting") in texts(in_front()).lower() and not fifteen(in_front()),
                ),
            ],
        ),
        talk=(notes, {}, [(t(SUM) + " || " + t("Pass me the salt, please."), fifteen)]),
        # the data is in one window and goes to another that is not open yet
        carry=(folder, {}, [(t("open the text editor and write down the names of the folders that are here"), names_the_folders)]),
        hop=(
            notes,
            {},
            [(t("open the clock and make it full screen"), lambda w: front() == CLOCK and width(in_front()) >= screen_width() - 2)],
        ),
        pair=(
            clock,
            {},
            [
                (t("open the calculator and the text editor"), lambda w: desk.window_of(CALCULATORS) and desk.window_of(EDITORS)),
                (t("close the calculator and the clock"), lambda w: not desk.window_of(CALCULATORS) and not desk.count(CLOCK)),
            ],
        ),
        # it answers in words, from the window and from a page that has to be opened
        ask=(
            ["kwrite", desk.agenda],
            {},
            [(t("what time is the dentist?"), lambda w: desk.says("4") and t("Tuesday: dentist at 4 in the afternoon") in texts(w))],
        ),
        calendar=(
            clock,
            {},
            [
                (t("can you check my calendar?"), lambda w: desk.says("?") and desk.tell_calendar()),
                (t("what do I have tomorrow?"), lambda w: desk.says("rosa", "11") and not desk.says(t("accountant"))),
            ],
        ),
        where=(notes, {}, [(t("where is the undo button?"), lambda w: desk.says(t("undo")))]),
        search=(
            clock,
            {},
            [(t("what is the latest version of Blender?"), lambda w: desk.says("blender") and any(c.isdigit() for c in desk.answer))],
        ),
        # a window that never stays still and publishes nothing: the words and the next program do not wait for it
        busy=(
            [sys.executable, str(HERE / "sample_busy.py"), "Chat"],
            SILENT,
            [(t("I need you to check, um, the clock."), lambda w: front() == CLOCK and len(desk.answer) > 5)],
        ),
        # the second one: the browser is behind, and the person repeats the verb because nothing happened yet
        web=(
            clock,
            {},
            [(t("Open Google."), page_in_front), (" | ".join((t("Open YouTube."), t("Open."), t("Open."))), page_in_front)],
        ),
        google=(
            clock,
            {},
            [
                (t("Search Google for how to buy a motorbike."), desk.opened("google.", t("motorbike"))),
                (
                    t("I told it to open the clock and it took too long. Uh, search for cooking videos on YouTube."),
                    desk.opened("youtube.com/results", t("cooking")),
                ),
                (t("Open YouTube."), desk.opened("youtube.com")),
            ],
        ),
        thunar=(["thunar", str(desk.folder)], {}, [(t("open the Photos folder"), lambda w: title(w).startswith(t("Photos")))]),
        calc=(sheet, {}, [(t("make the text bold"), None), (t("open the insert menu"), None)]),
        desk=(
            clock,
            {},
            [
                (t("turn the volume down"), lambda w: volume() < desk.volume - 0.05),
                (t("turn the volume up"), lambda w: volume() > desk.volume - 0.015),
                (t("go to the workspace below"), moved),
                (t("close this program"), lambda w: not desk.count(CLOCK)),
            ],
        ),
        # one click in a program that publishes nothing, and an order that does not need its window
        sight=(
            sheet,
            SILENT,
            [(t("open the insert menu"), None), (t("make the text bold"), None), (t("Open Google."), page_in_front)],
        ),
        blind=(["kcalc"], SILENT, [(t("seven plus eight, hit equals"), None)]),
    )
