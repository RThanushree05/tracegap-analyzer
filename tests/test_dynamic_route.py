from analyzer import analyze_project


def test_dynamic_route_with_query_and_fragment(tmp_path):
    (tmp_path / "client.js").write_text(
        "fetch(`/api/users/${userId}?tab=posts#latest`);"
    )
    (tmp_path / "server.js").write_text(
        "app.get('/api/users/:id', getUser);"
    )

    report = analyze_project(tmp_path)

    assert report["matched"] == 1
    assert report["mismatched"] == 0
