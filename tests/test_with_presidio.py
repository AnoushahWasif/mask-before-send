import pytest
from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
from presidio_analyzer.nlp_engine import NoOpNlpEngine

from mask_before_send.pakistan import CnicRecognizer, IbanRecognizer, PhoneRecognizer

TEXTS = {
    "en": "Sara Example, CNIC 3520200000000, 0300-0000000, PK36SCBL0000001123456702",
    "ur": "سارہ، شناختی کارڈ ۳۵۲۰۲۰۰۰۰۰۰۰۰، فون ۰۳۰۰-۰۰۰۰۰۰۰، PK36SCBL0000001123456702",
}


@pytest.mark.parametrize("language", TEXTS)
def test_presidio_engine_runs_all_three(language):
    registry = RecognizerRegistry(supported_languages=["en", "ur"])
    for recognizer in (CnicRecognizer, IbanRecognizer, PhoneRecognizer):
        registry.add_recognizer(recognizer(supported_language=language))
    engine = AnalyzerEngine(
        registry=registry,
        nlp_engine=NoOpNlpEngine([{"lang_code": code, "model_name": "none"} for code in TEXTS]),
        supported_languages=["en", "ur"],
    )
    results = engine.analyze(TEXTS[language], language=language, score_threshold=0.5)
    assert sorted(r.entity_type for r in results) == ["PK_CNIC", "PK_IBAN", "PK_PHONE"]
