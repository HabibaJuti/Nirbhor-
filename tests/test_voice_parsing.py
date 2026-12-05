from app.voice import parsing as p


def test_phone_from_bangla_digits():
    assert p.parse_phone("০১৭১২৩৪৫৬৭৮")["value"] == "01712345678"


def test_phone_from_spoken_words_with_double():
    r = p.parse_phone("জিরো এক সাত এক দুই তিন চার পাঁচ ছয় সাত আট")
    assert r["value"] == "01712345678" and r["valid"]
    assert p.extract_digits("জিরো এক ডাবল সাত") == "0177"


def test_phone_invalid_flagged():
    assert not p.parse_phone("এক দুই তিন")["valid"]


def test_pin_needs_four_digits():
    assert p.parse_pin("এক দুই তিন চার")["valid"]
    assert not p.parse_pin("এক দুই")["valid"]


def test_name_prefix_removed():
    assert p.parse_name("আমার নাম রহিমা বেগম")["value"] == "রহিমা বেগম"
    assert p.parse_name("my name is Rahima Begum")["value"] == "Rahima Begum"


def test_commands():
    assert p.parse_command("আমার কাজ দেখাও")["intent"] == "show_my_work"
    assert p.parse_command("আমার বুকিং দেখাও")["intent"] == "show_bookings"
    assert p.parse_command("আমার টাকা দেখাও")["intent"] == "show_money"
    a = p.parse_command("হ্যাঁ, আমি এই কাজটি করব")
    assert a["intent"] == "accept" and a["requires_confirmation"]
    r = p.parse_command("আমি কাজটি প্রত্যাখ্যান করছি")
    assert r["intent"] == "reject" and r["requires_confirmation"]
    s = p.parse_command("জরুরি সাহায্য দরকার")
    assert s["intent"] == "sos" and s["requires_confirmation"]


def test_negated_accept_is_not_accept():
    assert p.parse_command("আমি করব না")["intent"] == "reject"


def test_unknown_and_ambiguous_do_nothing():
    assert p.parse_command("আজকে আবহাওয়া ভালো")["intent"] is None
    assert p.parse_command("গ্রহণ প্রত্যাখ্যান")["intent"] is None


def test_low_confidence_forces_confirmation():
    r = p.interpret("command", "আমার কাজ দেখাও", min_confidence=0.6, confidence=0.3)
    assert r["uncertain"] and r["requires_confirmation"]
