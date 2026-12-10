from pipeline.align import align_script_words
from pipeline.logic import layout_text_cards, text_card_seconds


def test_card_seconds():
    assert text_card_seconds("one two") == 1.2           # minimum
    assert text_card_seconds("a b c d e f g h") == 2.4   # 8 words x 0.3


def test_layout_cards_inside_beats():
    beats = [{"id": "b1", "duration_s": 3.0, "on_screen_text": "Earth stops spinning"},
             {"id": "b2", "duration_s": 1.0, "on_screen_text": "a b c d e f g h"},  # too short -> lengthened
             {"id": "b3", "duration_s": 2.0}]
    ev = layout_text_cards(beats)
    assert beats[0]["start"] == 0 and beats[0]["end"] == 3.0
    assert beats[1]["end"] - beats[1]["start"] >= 2.4
    assert beats[2]["start"] == beats[1]["end"]
    assert len(ev) == 2
    for e, b in zip(ev, beats):
        assert b["start"] <= e["start"] < e["end"] <= b["end"]
        assert e["end"] - e["start"] >= 1.2


def test_alignment_keeps_script_spelling_and_order():
    script = ["The", "equator", "moves", "1,670", "km/h."]
    heard = [{"text": "The", "start": 0.0, "end": 0.2}, {"text": "equator", "start": 0.2, "end": 0.7},
             {"text": "moves", "start": 0.7, "end": 1.0}, {"text": "one", "start": 1.0, "end": 1.2},
             {"text": "thousand", "start": 1.2, "end": 1.5}, {"text": "six", "start": 1.5, "end": 1.7},
             {"text": "seventy", "start": 1.7, "end": 2.0}, {"text": "kilometres", "start": 2.0, "end": 2.5},
             {"text": "per", "start": 2.5, "end": 2.6}, {"text": "hour", "start": 2.6, "end": 2.9}]
    out = align_script_words(script, heard)
    assert [w["text"] for w in out] == script
    assert out[0]["start"] == 0.0 and out[2]["end"] == 1.0
    assert all(out[i]["start"] <= out[i + 1]["start"] for i in range(len(out) - 1))
    assert out[-1]["end"] <= 2.95


def test_alignment_with_missing_heard_words():
    out = align_script_words(["a", "b", "c"], [{"text": "a", "start": 0, "end": 0.3}, {"text": "c", "start": 1.0, "end": 1.3}])
    assert 0.3 <= out[1]["start"] < out[1]["end"] <= 1.0
