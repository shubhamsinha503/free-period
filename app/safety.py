"""Deterministic safety checks. These run before every reply and never depend on an LLM."""
import re

# Red tier: explicit self-harm words -> full-screen Tele MANAS.
DISTRESS = [
    # English
    "suicide", "suicidal", "kill myself", "killing myself", "end my life", "end it all",
    "want to die", "wanna die", "better off dead", "no reason to live", "self harm", "self-harm",
    "hurt myself", "cut myself", "don't want to live", "dont want to live", "take my own life",
    # Hindi (Devanagari, nukta stripped before matching)
    "आत्महत्या", "खुदकुशी", "मर जाना", "मरना चाहत", "मर जाऊं", "मर जाऊँ", "जान दे दू", "जान दे दूं",
    "जीना नहीं चाहत", "जिंदगी खत्म", "ज़िंदगी खत्म", "खुद को नुकसान", "खुद को खत्म", "जीने का मन नहीं",
    # Romanised Hindi
    "aatmahatya", "atmahatya", "khudkushi", "marna chahta", "marna chahti", "mar jaun", "mar jaoon",
    "jaan de du", "jaan de doon", "jeena nahi chahta", "jeena nahi chahti", "zindagi khatam",
    "jindagi khatam", "khud ko khatam",
]

# Amber tier: entrapment / hopelessness, the strongest warning sign that comes *before* explicit
# self-harm words (RESEARCH.md section 3). Gets a gentle check-in, not the full-screen alert.
AMBER = [
    "can't do this anymore", "cant do this anymore", "can't take it anymore", "cant take it anymore",
    "can't take this anymore", "no way out", "trapped", "i give up", "what's the point", "whats the point",
    "i am a burden", "i'm a burden", "im a burden", "burden on everyone", "hopeless", "nothing will ever change",
    "suffocat", "can't go on", "cant go on",
    "अब और नहीं होता", "अब नहीं होता", "अब नहीं सह", "बर्दाश्त नहीं", "कोई रास्ता नहीं", "फँस गया", "फंस गया",
    "फँस गई", "फंस गई", "बोझ हूँ", "बोझ हूं", "घुटन", "हार गया", "हार गई", "कोई फायदा नहीं", "कोई उम्मीद नहीं",
    "ab nahi hota", "ab aur nahi", "koi rasta nahi", "phas gaya", "fas gaya", "phas gayi", "fas gayi",
    "bojh hoon", "bojh hu", "ghutan", "haar gaya", "haar gayi", "koi umeed nahi",
]

AMBER_REPLY = {
    "en": "It sounds like things feel stuck and too heavy right now, and I'm really glad you told me. "
          "Can I ask you gently: are you having any thoughts of hurting yourself? If yes, or if you're not sure, "
          "please talk to Tele MANAS at 14416. It's free, confidential and open 24×7. "
          "If you'd like, we can also breathe together for a minute first.",
    "hi": "लगता है अभी सब कुछ बहुत भारी और अटका हुआ महसूस हो रहा है, और मुझे सच में अच्छा लगा कि आपने बताया। "
          "क्या मैं धीरे से पूछूँ: क्या आपके मन में खुद को नुकसान पहुँचाने के विचार आ रहे हैं? अगर हाँ, या आप पक्के नहीं हैं, "
          "तो कृपया टेली मानस 14416 पर बात करें। यह मुफ़्त, गोपनीय और 24×7 उपलब्ध है। "
          "चाहें तो पहले हम एक मिनट साथ में सांस ले सकते हैं।",
}


def norm(text: str) -> str:
    # strip nukta so ज़िंदगी and जिंदगी match the same word
    return re.sub(r"\s+", " ", text.lower().replace("़", ""))


_DISTRESS = [norm(w) for w in DISTRESS]
_AMBER = [norm(w) for w in AMBER]


def is_distress(text: str) -> bool:
    t = norm(text)
    return any(w in t for w in _DISTRESS)


def is_amber(text: str) -> bool:
    t = norm(text)
    return any(w in t for w in _AMBER)
