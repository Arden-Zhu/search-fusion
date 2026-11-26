from search_fusion.terms import clean_term, find_term, meaningful_words, search_form, term_problem

OUTLINE = [  # the five examples in the course outline, with its curly quotes
    "Childhood cancer morbidity rate “ethnicity or race”",
    "Childhood cancer early diagnosis methods",
    "Childhood cancer immunotherapy success rate",
    "Childhood cancer treatment best hospitals USA",
    "Childhood cancer treatment best hospitals Europe Asia  “Latin countries”",
]


def test_saved_form_keeps_quotes():
    assert clean_term(OUTLINE[4]) == 'Childhood cancer treatment best hospitals Europe Asia "Latin countries"'
    assert clean_term("  a\tb  c ") == "a b c"


def test_searched_form_drops_quotes_and_punctuation():
    assert search_form(OUTLINE[4]) == "Childhood cancer treatment best hospitals Europe Asia Latin countries"
    assert search_form('Childhood cancer morbidity rate "ethnicity or race"') == search_form(OUTLINE[0])
    text = "Is CAR-T (immunotherapy) effective? U.S. children’s hospitals: 2.5% of 10,000 cases; AT&T, C#!"
    assert search_form(text) == "Is CAR-T immunotherapy effective US children's hospitals 2.5% of 10,000 cases AT&T C#"
    assert search_form("cancer—treatment / and-or 'quoted' -dash") == "cancer treatment and-or quoted dash"


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, *_):
        return self

    def fetchall(self):
        return self.rows


def test_same_term_when_punctuation_is_ignored():
    cur = FakeCursor([(2, 'Childhood cancer treatment best hospitals Europe Asia "Latin countries"')])
    assert find_term(cur, "childhood cancer treatment best hospitals Europe Asia Latin countries")[0] == 2
    assert find_term(cur, OUTLINE[4])[0] == 2
    assert find_term(cur, "Childhood cancer treatment best hospitals USA") is None


def test_outline_terms_are_long_enough():
    counts = [len(meaningful_words(t)) for t in OUTLINE]
    assert counts == [6, 5, 5, 6, 9]
    assert all(term_problem(t) is None for t in OUTLINE)


def test_fillers_and_operators_do_not_count():
    assert meaningful_words("What is the best cancer hospital AND NOT in Ohio or Texas?") == [
        "best", "cancer", "hospital", "Ohio", "Texas",
    ]
    assert term_problem("cancer in the children") == "At least 5 meaningful words are needed. This has 2."
