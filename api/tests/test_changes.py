from datetime import date

from undercut.regulations.changes import changes_from_marks, diff_issues, normalise
from undercut.regulations.splitter import Chunk


def chunk(article: str, text: str, kind: str = "article", pink: str = "", id_is_pink: bool = False) -> Chunk:
    return Chunk(
        article=article,
        parent_article=None,
        title=None,
        text=text,
        part="ARTICLE B5: X",
        kind=kind,
        pink=pink,
        id_is_pink=id_is_pink,
    )


def test_normalise_ignores_layout_and_typography():
    a = "The “Safety Car” may be brought into opera-\ntion  to neutralise a TTCS – at any time."
    b = 'The "Safety Car" may be brought into operation to neutralise a TTCS - at any time.'
    assert normalise(a) == normalise(b)


def test_pink_marks():
    chunks = [
        chunk(
            "B5.13.2",
            "At any time whilst the Safety Car is deployed:",
            pink="whilst the Safety Car is deployed",
        ),
        chunk("B5.13.9", "New article.", pink="New article.", id_is_pink=True),
        chunk("B5.13.9a", "a. item", kind="item", pink="a. item"),  # items repeat their article
        chunk("B5.13.1", "Unchanged."),
    ]
    rows = changes_from_marks(chunks, "B", 9, date(2026, 10, 1))
    assert [(r.article, r.change_type, r.from_issue, r.to_issue) for r in rows] == [
        ("B5.13.2", "modified", 8, 9),
        ("B5.13.9", "added", 8, 9),
    ]
    assert rows[0].added_text == "whilst the Safety Car is deployed"
    assert rows[0].old_text is None and rows[0].source == "pink_marks"


def test_removed_article_from_marks():
    gone = Chunk(
        "B1.5.11", "B1.5", None, "", "ARTICLE B1: X", "removed", [8], deleted="B1.5.11 Rain Hazard ..."
    )
    new = chunk("B1.5.11", "a. The Race Director may ...", pink="a. The Race Director may ...", id_is_pink=True)
    rows = changes_from_marks([new, gone], "B", 9, None)
    assert [(r.article, r.change_type) for r in rows] == [("B1.5.11", "added"), ("B1.5.11", "removed")]
    assert rows[1].old_text == "B1.5.11 Rain Hazard ..." and rows[1].new_text is None


def test_diff_issues():
    old = [chunk("B1.1.1", "Same text."), chunk("B1.1.2", "Old wording."), chunk("B1.1.3", "Dropped.")]
    new = [chunk("B1.1.1", "Same  text."), chunk("B1.1.2", "New wording."), chunk("B1.1.4", "Fresh.")]
    rows = {r.article: r for r in diff_issues(old, new, "B", 8, 9, date(2026, 10, 1))}
    assert {a: r.change_type for a, r in rows.items()} == {
        "B1.1.2": "modified",
        "B1.1.3": "removed",
        "B1.1.4": "added",
    }
    assert (rows["B1.1.2"].old_text, rows["B1.1.2"].new_text) == ("Old wording.", "New wording.")
