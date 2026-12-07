from ds_project_template.example import add_two_numbers


def test_add_two_numbers():
    a, b = 5, 2
    result = add_two_numbers(a, b)
    expected = 7
    assert result == expected
    assert result != expected + 1
    assert result != expected - 1
    assert isinstance(result, int)
