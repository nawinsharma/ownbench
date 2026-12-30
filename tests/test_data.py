from ownbench.data import load_examples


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
