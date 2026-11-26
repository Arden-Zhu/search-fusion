"""AI search and summary, offline: no API is called."""

import pytest
from pydantic import ValidationError

from search_fusion import summary
from search_fusion.ai import prompt, urls_in_text
from search_fusion.ai.gemini_web import drop_glossary_marks, drop_label
from search_fusion.ai.openai_api import azure_base_url, read


def test_prompt_is_the_agreed_one():
    assert prompt("Childhood cancer early diagnosis methods") == (
        "Childhood cancer early diagnosis methods\n\nSearch the web and answer in at most 400 words. "
        "Cite your sources. Give the full URL of each source."
    )


def test_urls_in_text():
    text = ("See https://www.paho.org/en/documents/guide. [4] and (https://pubmed.ncbi.nlm.nih.gov/29056300/), "
            "[NCI](https://www.cancer.gov/about-cancer/diagnosis) or https://www.paho.org/en/documents/guide again.")
    assert urls_in_text(text) == [
        "https://www.paho.org/en/documents/guide",
        "https://pubmed.ncbi.nlm.nih.gov/29056300/",
        "https://www.cancer.gov/about-cancer/diagnosis",
    ]


def test_gemini_glossary_marks():
    text = "A complete blood count? and cytogenetic analysis? identify it. Is it rare?"
    buttons = ["complete blood count?", "cytogenetic analysis?", "Redo", "Copy"]
    assert drop_glossary_marks(text, buttons) == "A complete blood count and cytogenetic analysis identify it. Is it rare?"
    assert drop_label("Gemini said\n\nLeading hospitals for childhood cancer") == "Leading hospitals for childhood cancer"
    assert drop_label("Leading hospitals. Gemini said so.") == "Leading hospitals. Gemini said so."


def test_openai_citations_become_numbers():
    output = [{"type": "web_search_call", "action": {"type": "search"}},
              {"type": "message", "content": [{"type": "output_text", "text": "Fact one (who.int). Fact two (cdc.gov).",
               "annotations": [
                   {"type": "url_citation", "url": "https://who.int/a?utm_source=openai", "title": "WHO", "start_index": 9, "end_index": 18},
                   {"type": "url_citation", "url": "https://cdc.gov/b", "title": "CDC", "start_index": 29, "end_index": 38}]}]}]  # fmt: skip
    text, titles = read(output)
    assert text == "Fact one [1]. Fact two [2]."
    assert titles == {"https://who.int/a": "WHO", "https://cdc.gov/b": "CDC"}


def test_azure_address():
    assert azure_base_url("https://x.openai.azure.com/openai/v1/responses") == "https://x.openai.azure.com/openai/v1/"


def test_quotes_are_checked_in_the_answer():
    answer = clean = summary.clean("**Biopsy** is the only way to get an accurate diagnosis.[3] It’s rare.")
    assert clean == "Biopsy is the only way to get an accurate diagnosis. It’s rare."
    assert summary.quote_found("biopsy is the only  way to get an accurate diagnosis", answer)
    assert summary.quote_found("It's rare", answer)
    assert not summary.quote_found("imaging alone is enough", answer)
    assert not summary.quote_found("", answer)


def test_result_format_needs_every_answer():
    model = summary.result_format(["A", "B", "C"])
    position = {"support_quote": "q", "contradict_quote": ""}
    good = {"single_summaries": {"A": "a", "B": "b", "C": "c"},
            "claims": [{"claim": "x", "positions": {"A": position, "B": position, "C": position}}],
            "overall_summary": "o"}  # fmt: skip
    assert model.model_validate(good).overall_summary == "o"
    good["claims"][0]["positions"].pop("C")
    with pytest.raises(ValidationError):
        model.model_validate(good)


def test_support_anywhere_in_the_answer_wins():
    answer = "In one report, group A was highest. Overall, group B has the highest rate."
    both = {"support_quote": "group B has the highest rate", "contradict_quote": "group A was highest"}
    assert summary.position(both, answer) == ("support", "group B has the highest rate", True)
    made_up = {"support_quote": "group B is always highest", "contradict_quote": "group A was highest"}
    assert summary.position(made_up, answer) == ("contradict", "group A was highest", True)
    assert summary.position({"support_quote": "", "contradict_quote": " "}, answer) is None
    assert summary.position({"support_quote": "not there", "contradict_quote": ""}, answer) == ("support", "not there", False)
