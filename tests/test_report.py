from comicpipe.orchestrator.report import BookResult, RunReport


def test_report_counts_and_renders_human():
    report = RunReport(results=[
        BookResult("a", "ok", review_pages=["page_0003.png"]),
        BookResult("b", "skipped", reason="manga lane deferred"),
        BookResult("c", "failed", reason="corrupt archive"),
    ])
    text = report.render("human")
    assert "a" in text and "b" in text and "c" in text
    assert "1 ok" in text and "1 skipped" in text and "1 failed" in text
    assert "page_0003.png" in text
    assert "corrupt archive" in text


def test_report_llm_mode_is_errors_only():
    report = RunReport(results=[
        BookResult("zeta_ok_book", "ok"),
        BookResult("c", "failed", reason="boom"),
    ])
    text = report.render("llm")
    assert "c" in text and "boom" in text     # the failure is reported
    assert "zeta_ok_book" not in text          # an ok book is entirely excluded


def test_report_has_failures():
    assert RunReport(results=[BookResult("c", "failed")]).has_failures() is True
    assert RunReport(results=[BookResult("a", "ok")]).has_failures() is False


def test_human_report_shows_provenance_and_failures():
    r = BookResult("bk", "ok",
                   provenance={"western": 10, "full-page": 2},
                   detector_failures={"page_0158.jpg": "kumiko-timeout"})
    out = RunReport([r]).render("human")
    assert "panels by provenance: {'full-page': 2, 'western': 10}" in out
    assert "detection failures: 1 (kumiko-timeout: page_0158.jpg)" in out


def test_human_report_omits_lines_when_clean():
    r = BookResult("bk", "ok", provenance={"western": 10})
    out = RunReport([r]).render("human")
    assert "detection failures" not in out


def test_llm_report_flags_degraded_books():
    r = BookResult("bk", "ok", detector_failures={"p.jpg": "kumiko-crash"})
    out = RunReport([r]).render("llm")
    assert "DEGRADED bk: 1 detection failures" in out
