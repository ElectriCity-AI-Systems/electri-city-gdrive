"""Public feedback routing, without a real browser, account or network."""
import os
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMessageBox

from electridrive import github
from electridrive.ui.main_window import MainWindow
from electridrive.ui.session import DriveSession
from electridrive.ui.update_controller import UpdateController


@pytest.mark.parametrize("response, expected", [
    (b'{"has_discussions":true, "html_url":"https://example.com"}', True),
    (b'{"has_discussions":false}', False),
    (b'{"has_discussions":"true"}', False),
    (b'{"message":"rate limited"}', False),
    (b'[]', False),
    (b'not JSON', False),
    (TimeoutError(), False),
])
def test_discussions_probe_only_uses_public_metadata(monkeypatch, response, expected):
    def read(request, timeout):
        assert request.full_url == "https://api.github.com/repos/ElectriCity-AI-Systems/electri-city-gdrive"
        assert request.get_method() == "GET" and request.data is None
        assert request.get_header("Authorization") is None
        assert request.get_header("Cookie") is None
        assert 0 < timeout <= 3
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(github, "read_official_github", read)
    assert github.discussions_enabled() is expected


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    for key in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
        monkeypatch.setenv(key, str(tmp_path / key))
    monkeypatch.setattr(UpdateController, "start_automatic_check", lambda self: None)
    monkeypatch.setattr(DriveSession, "has_token", lambda self: False)
    session = DriveSession()
    monkeypatch.setattr(session, "submit", Mock())
    win = MainWindow(session)
    win.show()
    app.processEvents()
    yield win
    win.close()
    win.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("enabled, target", [(True, "discussions"), (False, "issues")])
def test_feedback_works_before_login_and_only_on_click(window, monkeypatch, enabled, target):
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url.toString()) or True)
    assert window.feedback_btn.isVisible() and window.feedback_btn.isEnabled()
    assert window.stack.currentWidget() is window.login
    window.session.submit.assert_not_called()
    window.feedback_btn.click()
    window.feedback_btn.click()
    window.session.submit.assert_called_once()
    request = window.session.submit.call_args
    assert request.args == (github.discussions_enabled,)
    assert not opened
    request.kwargs["on_result"](enabled)
    assert opened == [f"https://github.com/ElectriCity-AI-Systems/electri-city-gdrive/{target}"]
    assert window.feedback_btn.isEnabled()
    assert window.stack.currentWidget() is window.login


def test_worker_and_browser_failure_leave_usable_link(window, monkeypatch):
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: False)
    warning = Mock()
    monkeypatch.setattr(QMessageBox, "warning", warning)
    window.feedback_btn.click()
    window.session.submit.call_args.kwargs["on_error"]("private details")
    message = warning.call_args.args[2]
    assert "https://github.com/ElectriCity-AI-Systems/electri-city-gdrive/issues" in message
    assert "private details" not in message
    assert window.feedback_btn.isEnabled()
