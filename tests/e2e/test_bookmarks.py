"""Ярлыки (избранные пути): меню ★ у строки пути, файл ~/.sprutio-bookmarks в домашней папке. fork_only."""
import os
import sys

import pytest

from uihelpers import SHOTS

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))
from test_remote import conn_params  # noqa: E402

pytestmark = pytest.mark.fork_only("ярлыки")

BM = ".sprutio-bookmarks"


@pytest.fixture()
def bm_file(api):
    path = api.home + "/" + BM
    try:
        api.remove([path])
    except Exception:
        pass
    yield path
    try:
        api.remove([path])
    except Exception:
        pass


def wait_path(page, side, path):
    page.wait_for_function("([s, p]) => FM[s].session.path === p && "
                           "document.getElementById('fm-fork-path-' + s).value.length > 0", arg=[side, path],
                           timeout=15000)


def open_menu(page, side="Left"):
    page.locator(".fm-fork-path-group[data-side=%s] .fm-fork-bm-btn" % side).click()
    menu = page.locator(".fm-fork-bookmarks-menu").last
    menu.wait_for(state="visible", timeout=10000)
    return menu


def test_parse_and_insert(fm_page):
    r = fm_page.evaluate("""() => {
        const text = '# comment\\nЛоги = /var/log\\nМой сайт\\n    Корень = www/site\\n    /srv/x/y\\n' +
                     'Отдельно = docs\\n\\n[SftpUser@SSHD]\\nmoi_sklad = cdn/public_html/moi_sklad\\n';
        const p = FMFork.parseBookmarks(text);
        return {
            local: p[''],
            remote: p['sftpuser@sshd'],
            addLocal: FMFork.addBookmarkLine(text, {type: 'home'}, 'Новый = a/b'),
            addNew: FMFork.addBookmarkLine('Логи = /var/log\\n', {type: 'ftp', server_id: 999, host: 'h.example'},
                                           'x = y'),
        };
    }""")
    assert r["local"][0] == {"name": "Логи", "path": "/var/log"}
    assert r["local"][1]["name"] == "Мой сайт"
    assert r["local"][1]["items"] == [{"name": "Корень", "path": "www/site"}, {"name": "y", "path": "/srv/x/y"}]
    assert r["local"][2] == {"name": "Отдельно", "path": "docs"}
    assert r["remote"] == [{"name": "moi_sklad", "path": "cdn/public_html/moi_sklad"}]
    lines = r["addLocal"].split("\n")
    assert lines.index("Новый = a/b") < lines.index("[SftpUser@SSHD]")   # в секцию этого сервера (до [..])
    assert r["addNew"] == "Логи = /var/log\n\n[h.example]\nx = y\n"


def test_menu_two_levels_and_open(fm_page, api, work, bm_file):
    api.mkdir(work + "/sub")
    api.mkdir(work + "/sub/deep")
    rel = work[len(api.home) + 1:]
    api.write(bm_file, "Рабочая = %s\nПроект\n    Глубоко = %s/sub/deep\n" % (rel, rel))
    menu = open_menu(fm_page, "Left")
    assert menu.locator(".x-menu-item-text", has_text="Рабочая").count() == 1
    os.makedirs(SHOTS, exist_ok=True)
    fm_page.screenshot(path=os.path.join(SHOTS, "fork-bookmarks-menu.png"))
    menu.locator(".x-menu-item", has_text="Проект").hover()
    sub = fm_page.locator(".x-menu", has_text="Глубоко").last
    sub.wait_for(state="visible", timeout=5000)
    sub.locator(".x-menu-item", has_text="Глубоко").click()
    wait_path(fm_page, "Left", work + "/sub/deep")
    menu = open_menu(fm_page, "Left")
    menu.locator(".x-menu-item", has_text="Рабочая").click()
    wait_path(fm_page, "Left", work)


def test_add_current_folder(fm_page, api, work, bm_file):
    api.mkdir(work + "/moi_sklad")
    fm_page.evaluate("p => FM.Actions.Open.execute(FM.Left, p)", work + "/moi_sklad")
    wait_path(fm_page, "Left", work + "/moi_sklad")
    menu = open_menu(fm_page, "Left")
    assert menu.locator(".x-menu-item", has_text="No bookmarks").count() == 1
    menu.locator(".x-menu-item", has_text="Add current folder").click()
    box = fm_page.locator(".x-message-box")
    box.wait_for(timeout=5000)
    assert box.locator("input").input_value() == "moi_sklad"
    box.locator(".x-btn", has_text="OK").click()
    fm_page.wait_for_timeout(1500)
    content = api.read(bm_file)["content"]
    assert "moi_sklad = %s/moi_sklad" % work[len(api.home) + 1:] in content
    assert content.startswith("#")                       # шаблон с подсказкой по формату
    menu = open_menu(fm_page, "Left")
    assert menu.locator(".x-menu-item-text", has_text="moi_sklad").count() == 1


def test_edit_creates_template(fm_page, api, bm_file):
    menu = open_menu(fm_page, "Left")
    menu.locator(".x-menu-item", has_text="Edit bookmarks").click()
    fm_page.wait_for_selector(".fm-editor-window .ace_editor", timeout=15000)
    assert BM in fm_page.locator(".fm-editor-window .x-title-text").first.inner_text()
    assert "[user@host]" in api.read(bm_file)["content"]
    # правка и Ctrl+S сохраняются в тот же файл
    fm_page.evaluate("ace.edit(document.querySelector('.fm-editor-window .ace_editor')).setValue('Логи = /var/log\\n')")
    fm_page.locator(".fm-editor-window .ace_text-input").focus()
    fm_page.keyboard.press("Control+s")
    fm_page.wait_for_timeout(1500)
    assert api.read(bm_file)["content"] == "Логи = /var/log\n"
    fm_page.evaluate("Ext.getCmp(document.querySelector('.fm-editor-window').id).close()")


def test_sftp_section(fm_page, api, bm_file):
    d = api.call("/actions/sftp/create", {"params": conn_params("sftp")})["data"]
    try:
        api.write(bm_file, "Локальный = /tmp\n\n[sftpuser@sshd]\nКорень SFTP = /\n")
        fm_page.evaluate("""id => new Promise(ok => FM.backend.ajaxSend('/actions/main/init_session', {
            params: {session: {type: 'sftp', server_id: id, path: '.'}},
            success: r => { const data = Ext.util.JSON.decode(r.responseText).data;
                            if (data.listing.path !== '/') data.listing.items.unshift({name: '..', is_dir: true});
                            FM.getApplication().fireEvent(FM.Events.main.initSession, data, [FM.Right]); ok(); }}))""",
                         int(d["id"]))
        fm_page.wait_for_function("FM.Right.session.type === 'sftp'", timeout=15000)
        # ярлыков с другой секции нет, своя секция — есть
        menu = open_menu(fm_page, "Right")
        assert menu.locator(".x-menu-item-text", has_text="Корень SFTP").count() == 1
        assert menu.locator(".x-menu-item-text", has_text="Локальный").count() == 0
        menu.locator(".x-menu-item", has_text="Корень SFTP").click()
        fm_page.wait_for_function("FM.Right.session.path === '/'", timeout=15000)
        menu = open_menu(fm_page, "Left")
        assert menu.locator(".x-menu-item-text", has_text="Локальный").count() == 1
        assert menu.locator(".x-menu-item-text", has_text="Корень SFTP").count() == 0
    finally:
        api.call("/actions/sftp/remove", {"params": {"id": d["id"]}})


def test_bookmarks_in_server_menu(page, creds, api, work, bm_file):
    """Ярлыки — и в выпадающем меню сервера панели: «Домашний сервер» → ярлыки, «Удалённый сервер» → user@host → ярлыки."""
    from uihelpers import login
    d = api.call("/actions/sftp/create", {"params": conn_params("sftp")})["data"]
    try:
        api.mkdir(work + "/deep")
        api.write(bm_file, "Проект\n    Глубоко = %s/deep\n\n[sftpuser@sshd]\nКорень SFTP = /\n"
                  % work[len(api.home) + 1:])
        for side in ("Left", "Right"):
            api.call("/actions/main/save_session", {"session": api.session(api.home), "order": side})
        login(page, creds)
        page.wait_for_function("FM.Left.getFastMenuButton().menu && FM.Left.getFastMenuButton().menu.items.getAt(0)"
                               ".menu", timeout=15000)
        home_text = page.evaluate("FM.Actions.HomeFtp.getMenuText()")
        remote_text = page.evaluate("FM.Actions.RemoteConnections.getMenuText()")
        page.wait_for_timeout(600)
        page.locator("#" + page.evaluate("FM.Left.getFastMenuButton().id")).click()
        page.locator(".x-menu-item:visible", has_text=home_text).first.hover()
        page.locator(".x-menu-item:visible", has_text="Проект").last.hover()
        page.locator(".x-menu-item:visible", has_text="Глубоко").last.click()
        page.wait_for_function("p => FM.Left.session.path === p", arg=work + "/deep", timeout=15000)
        page.wait_for_timeout(600)
        page.locator("#" + page.evaluate("FM.Left.getFastMenuButton().id")).click()
        page.locator(".x-menu-item:visible", has_text=remote_text).first.hover()
        page.locator(".x-menu-item:visible", has_text="sftpuser@sshd").last.hover()
        os.makedirs(SHOTS, exist_ok=True)
        page.screenshot(path=os.path.join(SHOTS, "fork-bookmarks-server-menu.png"))
        page.locator(".x-menu-item:visible", has_text="Корень SFTP").last.click()
        page.wait_for_function("FM.Left.session.type === 'sftp' && FM.Left.session.path === '/'", timeout=20000)
    finally:
        api.call("/actions/sftp/remove", {"params": {"id": d["id"]}})


def test_back_across_servers(fm_page, api):
    """Назад/Вперёд между домашним сервером и SFTP-подключением."""
    d = api.call("/actions/sftp/create", {"params": conn_params("sftp")})["data"]
    try:
        fm_page.evaluate("FM.helpers.SetActivePanel(FM.Left)")
        home = fm_page.evaluate("FM.Left.session.path")
        fm_page.evaluate("""id => FM.Actions.OpenRemoteConnection.execute(FM.Left, {type: 'sftp', server_id: id, path: '.'})""",
                         int(d["id"]))
        fm_page.wait_for_function("FM.Left.session.type === 'sftp'", timeout=20000)
        fm_page.evaluate("FMFork.navigateHistory(FM.Left, -1)")
        fm_page.wait_for_function("p => FM.Left.session.type === 'home' && FM.Left.session.path === p", arg=home,
                                  timeout=20000)
        fm_page.evaluate("FMFork.navigateHistory(FM.Left, 1)")
        fm_page.wait_for_function("FM.Left.session.type === 'sftp'", timeout=20000)
    finally:
        api.call("/actions/sftp/remove", {"params": {"id": d["id"]}})
