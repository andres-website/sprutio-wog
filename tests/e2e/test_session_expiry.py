"""Истёкшая сессия: запрос /actions/* уходит на /login — интерфейс переходит на вход, а не висит. fork_only."""
import pytest

pytestmark = pytest.mark.fork_only("переход на вход при истёкшей сессии")


def test_expired_session_goes_to_login(fm_page):
    page = fm_page
    page.wait_for_function("() => window.FMFork && window.Ext && Ext.Ajax", timeout=15000)
    page.context.clear_cookies(name="token")
    page.evaluate("() => Ext.Ajax.request({url: '/actions/files/list', method: 'POST', params: '{}'})")
    page.wait_for_url("**/login**", timeout=15000)
    assert "next=" in page.url
