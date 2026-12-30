import pytest

from ownbench.data import DataError, load_examples, render_prompt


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


def test_folder_pairs_inputs_with_expected_files(tmp_path):
    (tmp_path / "a.txt").write_text("first")
    (tmp_path / "a.expected.txt").write_text("one\n")
    (tmp_path / "b.png").write_bytes(b"png")
    (tmp_path / "b.expected.json").write_text('{"n": 2}')
    a, b = load_examples(tmp_path)
    assert (a.id, a.inputs, a.expected) == ("a.txt", {"input": "first"}, "one\n")
    assert b.image and b.expected == '{"n": 2}'


def test_folder_input_without_expected_is_rejected(tmp_path):
    (tmp_path / "a.txt").write_text("first")
    with pytest.raises(DataError, match="a.txt"):
        load_examples(tmp_path)


def test_folder_expected_without_input_is_rejected(tmp_path):
    (tmp_path / "a.expected.txt").write_text("x")
    with pytest.raises(DataError, match="a.expected.txt"):
        load_examples(tmp_path)


def test_unsupported_file_type_is_rejected(tmp_path):
    (tmp_path / "a.pdf").write_bytes(b"%PDF")
    (tmp_path / "a.expected.txt").write_text("x")
    with pytest.raises(DataError, match="a.pdf"):
        load_examples(tmp_path)


def test_prompt_fills_columns_but_leaves_json_and_inserted_text_alone(tmp_path):
    path = tmp_path / "d.csv"
    path.write_text("text,expected\nsee {text},x\n")
    [example] = load_examples(path)
    assert render_prompt('Return {"a": 1}: {text}', example) == 'Return {"a": 1}: see {text}'


@pytest.mark.parametrize("prompt", ["Read {expected}", "Read {typo}", "No input at all"])
def test_prompt_that_misses_the_data_is_rejected(tmp_path, prompt):
    path = tmp_path / "d.csv"
    path.write_text("text,expected\nhi,x\n")
    [example] = load_examples(path)
    with pytest.raises(DataError):
        render_prompt(prompt, example)
