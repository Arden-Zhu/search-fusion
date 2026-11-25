from search_fusion.terms import clean_term, meaningful_words, term_problem

OUTLINE = [  # the five examples in the course outline, with its curly quotes
    "Childhood cancer morbidity rate “ethnicity or race”",
    "Childhood cancer early diagnosis methods",
    "Childhood cancer immunotherapy success rate",
    "Childhood cancer treatment best hospitals USA",
    "Childhood cancer treatment best hospitals Europe Asia  “Latin countries”",
]


def test_quotes_and_spaces_are_removed():
    assert clean_term(OUTLINE[4]) == "Childhood cancer treatment best hospitals Europe Asia Latin countries"
    assert clean_term('Childhood cancer morbidity rate "ethnicity or race"') == clean_term(OUTLINE[0])
    assert clean_term("  a\tb  c ") == "a b c"


def test_punctuation_inside_words_and_numbers_is_kept():
    text = "Is CAR-T (immunotherapy) effective? U.S. children’s hospitals: 2.5% of 10,000 cases; AT&T, C#!"
    assert clean_term(text) == "Is CAR-T immunotherapy effective US children's hospitals 2.5% of 10,000 cases AT&T C#"
    assert clean_term("cancer—treatment / and-or 'quoted' -dash") == "cancer treatment and-or quoted dash"


def test_outline_terms_are_long_enough():
    counts = [len(meaningful_words(t)) for t in OUTLINE]
    assert counts == [6, 5, 5, 6, 9]
    assert all(term_problem(t) is None for t in OUTLINE)


def test_fillers_and_operators_do_not_count():
    assert meaningful_words("What is the best cancer hospital AND NOT in Ohio or Texas?") == [
        "best", "cancer", "hospital", "Ohio", "Texas",
    ]
    assert term_problem("cancer in the children") == "At least 5 meaningful words are needed. This has 2."
