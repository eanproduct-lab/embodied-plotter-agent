from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_recording_controls_are_one_click_without_browser_prompts() -> None:
    script = (PROJECT_ROOT / "app/static/recording.js").read_text(encoding="utf-8")
    page = (PROJECT_ROOT / "app/static/recording.html").read_text(encoding="utf-8")

    assert "window.confirm" not in script
    assert "window.prompt" not in script
    assert "recordJob.approval_phrase" in script
    assert "recordJob.execution_phrase" in script
    assert 'confirmation: "HOME ALL"' in script
    assert "Exact human confirmation" not in page
    assert 'id="operator-console"' in page


def test_full_ui_buttons_do_not_require_popup_or_review_checkbox() -> None:
    script = (PROJECT_ROOT / "app/static/app.js").read_text(encoding="utf-8")
    page = (PROJECT_ROOT / "app/static/index.html").read_text(encoding="utf-8")

    assert "window.confirm" not in script
    assert "review-check" not in script
    assert "review-check" not in page
    assert "currentJob.approval_phrase" in script
    assert "currentJob.execution_phrase" in script
    assert 'addEventListener("click", executePhysical)' in script
