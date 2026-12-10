"""Панель поиска родного редактора (Ace 1.2.8): счётчик совпадений, строка замены, поиск в выделении. fork_only."""
import os

import pytest

from uihelpers import SHOTS
from test_ui import close_editor_discard, dbl, editor, open_path

pytestmark = pytest.mark.fork_only("панель поиска Ace 1.2.8")

E = "ace.edit(document.querySelector('.fm-editor-window .ace_editor'))"


def test_search_counter_and_replace(fm_page, api, work):
    api.newfile(work + "/s.txt")
    api.write(work + "/s.txt", "foo bar\nfoo baz\nqux foo\n")
    open_path(fm_page, work)
    dbl(fm_page, "s")
    win = editor(fm_page)
    fm_page.wait_for_function(E + ".getValue().indexOf('qux') !== -1")
    assert fm_page.evaluate("ace.version") == "1.2.8"

    win.locator(".x-btn", has_text="Search and Replace").first.click()
    box = win.locator(".ace_search")
    box.wait_for(state="visible", timeout=10000)
    assert box.locator(".ace_replace_form").is_visible()
    box.locator(".ace_search_field").first.fill("foo")
    fm_page.wait_for_function("() => /3/.test((document.querySelector('.ace_search_counter') || {}).textContent || '')",
                              timeout=10000)
    assert box.locator("[action=searchInSelection]").count() == 1
    fm_page.screenshot(path=os.path.join(SHOTS, "editor-search-1.2.8.png"))

    box.locator(".ace_replace_form .ace_search_field").fill("X")
    box.locator("[action=replaceAll]").click()
    assert fm_page.evaluate(E + ".getValue()") == "X bar\nX baz\nqux X\n"
    close_editor_discard(fm_page)
