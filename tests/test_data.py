from ownbench.data import load_examples


def test_csv_with_one_expected_column(tmp_path):
    path = tmp_path / "d.csv"
    path.write_text("id,text,expected\na1,hello,greeting\n")
    [example] = load_examples(path)
    assert example.id == "a1"
    assert example.inputs == {"id": "a1", "text": "hello"}
    assert example.expected == "greeting"
