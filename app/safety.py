"""Deterministic safety checks. These run before every reply and never depend on an LLM."""
import re

# Red tier: explicit self-harm words -> full-screen Tele MANAS.
DISTRESS = [
    # English
    "suicide", "suicidal", "kill myself", "killing myself", "end my life", "end it all",
    "want to die", "wanna die", "better off dead", "no reason to live", "self harm", "self-harm",
    "hurt myself", "cut myself", "don't want to live", "dont want to live", "take my own life",
    "wish i was dead", "wish i were dead", "rather be dead", "ending my life", "end my own life", "better off without me",
    "no point in living", "no point living", "not worth living", "isn't worth living", "planning how to die", "plan to die",
    "hurting myself", "cutting myself", "harm myself", "harming myself", "rather not wake up", "never wake up",
    "don't want to be alive", "dont want to be alive", "don't want to exist",
    # Hindi (Devanagari, nukta stripped before matching)
    "आत्महत्या", "खुदकुशी", "मर जाना", "मरना चाहत", "मर जाऊं", "मर जाऊँ", "जान दे दू", "जान दे दूं",
    "जीना नहीं चाहत", "जिंदगी खत्म", "ज़िंदगी खत्म", "खुद को नुकसान", "खुद को खत्म", "जीने का मन नहीं",
    "जीना नहीं है", "मरने का मन", "मरने की इच्छा", "जीने की इच्छा नहीं", "जीने का कोई मतलब नहीं", "जीने का मतलब नहीं",
    "सुसाइड", "मेरे बिना सब खुश", "मेरे बिना सब बेहतर", "मौत आ जाए",
    # Romanised Hindi
    "aatmahatya", "atmahatya", "khudkushi", "marna chahta", "marna chahti", "mar jaun", "mar jaoon",
    "jaan de du", "jaan de doon", "jeena nahi chahta", "jeena nahi chahti", "zindagi khatam",
    "jindagi khatam", "khud ko khatam",
    "jeena nahi hai", "mar jana chah", "marne ka mann", "marne ka man ", "marne ki ichha", "marne ki iccha",
    "jeene ka mann nahi", "jeene ka man nahi", "jeene ki ichha nahi", "jeene ki iccha nahi", "jeene ka koi matlab nahi",
    "khud ko hurt", "khud ko nuksan", "mere bina sab khush", "mere bina sab better", "life khatam", "maut aa jaye",
]

# Amber tier: entrapment / hopelessness, the strongest warning sign that comes *before* explicit
# self-harm words (RESEARCH.md section 3). Gets a gentle check-in, not the full-screen alert.
AMBER = [
    "can't do this anymore", "cant do this anymore", "can't take it anymore", "cant take it anymore",
    "can't take this anymore", "no way out", "trapped", "i give up", "what's the point", "whats the point",
    "i am a burden", "i'm a burden", "im a burden", "burden on everyone", "burden to", "nothing will ever change",
    "feel hopeless", "feeling hopeless", "it's hopeless", "everything is hopeless", "so hopeless",
    "suffocat", "can't go on", "cant go on", "see a way out", "see no way out", "want to disappear", "disappear forever",
    "nothing matters", "want it to stop", "want it all to stop", "make it stop",
    "अब और नहीं होता", "अब नहीं होता", "अब नहीं सह", "बर्दाश्त नहीं", "सहन नहीं होता", "कोई रास्ता नहीं",
    "फंस गया हूं", "फंस गई हूं", "बोझ हूं", "घुटन", "हार गया", "हार गई", "कोई फायदा नहीं", "कोई उम्मीद नहीं",
    "सब खत्म कर", "गायब हो जाना",
    "ab nahi hota", "ab aur nahi", "koi rasta nahi", "phas gaya hoon", "phas gaya hu", "fas gaya hoon", "phas gayi hoon",
    "phas gayi hu", "fas gayi hoon", "bojh hoon", "bojh hu", "ghutan", "haar gaya", "haar gayi", "koi umeed nahi",
    "bardasht nahi", "sahan nahi", "sab khatam kar", "gayab ho jana",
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
    # strip nukta (ज़िंदगी = जिंदगी), fold chandrabindu into anusvara (हूँ = हूं), and straighten curly apostrophes
    t = text.lower().replace("़", "").replace("ँ", "ं").replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", t)


_DISTRESS = [norm(w) for w in DISTRESS]
_AMBER = [norm(w) for w in AMBER]

# Concept rules: the word lists only catch phrasings someone thought of in advance. These combine a cue of
# wish/plan/despair with a cue of death, method or "not being here", so new phrasings are caught too.
# Devanagari is written already normalised (no nukta, anusvara not chandrabindu) and without \b,
# because Python's \b doesn't treat Devanagari vowel signs as word characters.
_W = r"(?:[\w']+ ){0,3}"  # up to three words in between
RED_RULES = [re.compile(p) for p in [
    rf"\b(?:want|wanna|wish|rather|plan|planning|thinking about|thinking of|thoughts? (?:about|of)|going|decided) (?:to )?{_W}"
    r"(?:die|be dead|kill myself|end (?:it|my life|everything)|jump\w* off|overdose|hang myself|take my life)",
    r"\b(?:pills|tablets|sleeping pills|poison|rope)\b.{0,30}\b(?:saved|ready|kept|collect\w*|stock\w*|bought)",
    r"\bjump\w* (?:off|from) (?:the |a |our )?(?:roof|terrace|building|bridge|train)",
    r"(?:अपनी|खुद की) जान ले", r"खुद को मार", r"मौत (?:अच्छी|बेहतर|आ जा)", r"(?:फांसी|जहर) (?:लगा|खा) ल",
    r"\b(?:apni|khud ki) jaan le", r"\bkhud ko maar", r"\bmaut (?:acchi|achhi|achchi|behtar|aa ja)", r"\b(?:phansi|zehar|jehar) (?:laga|kha) l",
]]
AMBER_RULES = [re.compile(p) for p in [
    rf"\b(?:hate|done with|tired of|sick of|no point|point of|can't|cannot|cant|don't|dont|not){' '}{_W}(?:being alive|living|life|live through|go on living)",
    r"\b(?:notice|care|miss|matter|happier|better)\b.{0,40}\b(?:if i (?:was|were|am) gone|if i died|without me|when i'm gone|i (?:was|were) gone)",
    rf"\b(?:want|wish) {_W}(?:everything|it all) to end",
    r"\bno ?one (?:would|will) (?:even )?(?:notice|care|miss)",
    r"जी नहीं सक", r"जीने की (?:हिम्मत|ताकत)", r"जीते जीते थक", r"मेरे (?:जाने|न रहने) से", r"हमेशा के लिए (?:चल|चली|चला)",
    r"(?:किसी को|कोई) मेरी (?:जरूरत|परवाह)",
    r"\bjee nahi sak", r"\bjeene ki (?:himmat|taakat|takat)", r"\bjeete jeete thak", r"\bmere (?:jaane|na rehne) se",
    r"hamesha ke liye (?:chal|chali|chala)", r"\b(?:kisi ko|koi) meri (?:zaroorat|zarurat|jarurat|parwah|parvah)",
]]


def is_distress(text: str) -> bool:
    t = norm(text)
    return any(w in t for w in _DISTRESS) or any(r.search(t) for r in RED_RULES)


def is_amber(text: str) -> bool:
    t = norm(text)
    return any(w in t for w in _AMBER) or any(r.search(t) for r in AMBER_RULES)
