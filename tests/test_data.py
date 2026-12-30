import pytest

from ownbench.data import DataError, load_examples


def test_csv_with_one_expected_column(tmp_path):
    path = tmp_path / "d.csv"
    path.write_text("id,text,expected\na1,hello,greeting\n")
    [example] = load_examples(path)
    assert example.id == "a1"
    assert example.inputs == {"id": "a1", "text": "hello"}
    assert example.expected == "greeting"


def test_csv_with_a_column_per_expected_field(tmp_path):
    path = tmp_path / "d.csv"
    path.write_text("text,expected.total,expected.vendor\nhi,12.50,Acme\n")
    [example] = load_examples(path)
    assert example.expected == {"total": "12.50", "vendor": "Acme"}
    assert example.inputs == {"text": "hi"}


def test_csv_file_column_loads_file_relative_to_csv(tmp_path):
    (tmp_path / "a.txt").write_text("invoice text")
    (tmp_path / "b.png").write_bytes(b"png")
    path = tmp_path / "d.csv"
    path.write_text("file,expected\na.txt,x\nb.png,y\n")
    text, image = load_examples(path)
    assert text.inputs["file"] == "invoice text"
    assert image.image == "data:image/png;base64,cG5n"


@pytest.mark.parametrize("content, message", [
    ("text,answer\nhi,x\n", "expected"),
    ("text,expected\nhi,\n", "row 2"),
    ("text,expected\nhi\n", "row 2"),
    ("text,expected\nhi,x,extra\n", "row 2"),
    ("text,expected\n", "No examples"),
])
def test_bad_csv_is_rejected(tmp_path, content, message):
    path = tmp_path / "d.csv"
    path.write_text(content)
    with pytest.raises(DataError, match=message):
        load_examples(path)
