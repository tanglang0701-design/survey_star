from survey_mcp.tools_webpage import check_html_warnings


def test_clean_echarts_page_has_no_warnings():
    html = """<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="stylesheet" href="https://g.alicdn.com/code/lib/normalize.css/8.0.1/normalize.css"></head>
    <body><div id="chart" style="height:360px"></div>
    <a href="https://example.com">link</a>
    <script src="https://g.alicdn.com/code/lib/echarts/5.6.0/echarts.min.js"></script>
    <script>var chart = echarts.init(document.getElementById('chart'));</script>
    </body></html>"""
    assert check_html_warnings(html) == []


def test_detects_protocol_latest_and_unknown_cdn():
    html = '<script src="http://g.alicdn.com/code/lib/echarts/5.6.0/echarts.min.js"></script>'
    warnings = check_html_warnings(html)
    assert any("http://" in w for w in warnings)

    html = '<script src="https://g.alicdn.com/code/lib/echarts/@latest/echarts.min.js"></script>'
    assert any("latest" in w for w in check_html_warnings(html))

    html = '<script src="https://g.alicdn.com/code/lib/echarts/echarts.min.js"></script>'
    assert any("latest" in w or "版本" in w for w in check_html_warnings(html))

    html = '<script src="https://unknown-cdn.example.com/echarts.min.js"></script>'
    assert any("阿里云 CDN" in w for w in check_html_warnings(html))


def test_detects_sandbox_and_form_and_suspicious():
    html = "<script>localStorage.setItem('a','b'); document.cookie; window.parent.postMessage('x','*');</script>"
    warnings = check_html_warnings(html)
    assert any("localStorage" in w for w in warnings)
    assert any("document.cookie" in w for w in warnings)
    assert any("window.parent" in w for w in warnings)

    assert any("form" in w for w in check_html_warnings('<form action="/x"></form>'))
    assert any("混淆" in w for w in check_html_warnings("<script>eval(atob('aGk='))</script>"))
    assert any("new Function" in w for w in check_html_warnings("<script>new Function('a')()</script>"))
    assert any("http://" in w for w in check_html_warnings("<style>body{background:url(http://a/b.png)}</style>"))
