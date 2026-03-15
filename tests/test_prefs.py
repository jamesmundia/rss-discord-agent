from shared.prefs import keyword_score, merge_feedback, tokenize


def test_tokenize_filters_short_and_stop_words():
    out = tokenize("This is a practical post about serverless architecture in AWS")
    assert "this" not in out
    assert "aws" in out
    assert "serverless" in out


def test_merge_feedback_updates_weights():
    current = {"aws": 1.0}
    updated = merge_feedback(current, ["aws", "lambda"], signal="like")
    assert updated["aws"] > 1.0
    assert updated["lambda"] > 0.0


def test_keyword_score_bounds():
    weights = {"aws": 2.0, "lambda": 1.0}
    score = keyword_score(["aws", "lambda", "tutorial"], weights)
    assert 0.0 <= score <= 1.0
