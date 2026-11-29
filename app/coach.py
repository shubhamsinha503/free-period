"""What Free Period says: the research-backed stressor map, the conversational demo coach,
Work templates, and the LLM system prompts built from the same map (see RESEARCH.md)."""
import re

from .safety import norm


def detect_lang(text: str, fallback: str = "en") -> str:
    return "hi" if re.search(r"[ऀ-ॿ]", text) else fallback


# Each stressor: keywords, then per language: v = validate, ask = follow-up question, step = one practical step.
# First match wins, so specific stressors come before the broad "overload" rule.
STRESSORS = [
    {"name": "election duty",
     "keys": ["election", "blo", "sir duty", "sir work", "voter", "census", "survey duty",
              "चुनाव", "बीएलओ", "मतदाता", "वोटर", "जनगणना", "सर्वे", "chunav", "janganana"],
     "en": {"v": "Running voter lists or census work on top of teaching is a huge load. This pressure is not a sign that you are failing.",
            "ask": "How long have you been on this duty, and is it clashing with exams or classes?",
            "step": "Under the RTE Act (Section 27), teachers can be given election, census and disaster duty, but not other non-academic work. "
                    "If a deadline is unrealistic, ask your supervisor for the timeline in writing, and keep your teachers' union in the loop."},
     "hi": {"v": "पढ़ाने के साथ वोटर लिस्ट या जनगणना का काम बहुत भारी बोझ है। यह दबाव आपकी नाकामी नहीं है।",
            "ask": "यह ड्यूटी कब से चल रही है, और क्या यह परीक्षा या कक्षाओं से टकरा रही है?",
            "step": "शिक्षा का अधिकार कानून (धारा 27) के तहत शिक्षकों से चुनाव, जनगणना और आपदा का काम लिया जा सकता है, बाकी गैर-शैक्षणिक काम नहीं। "
                    "अगर समय-सीमा नामुमकिन लगे, तो सुपरवाइज़र से लिखित में समय-सीमा माँगें और अपने शिक्षक संघ को साथ रखें।"}},
    {"name": "unpaid salary",
     "keys": ["salary", "unpaid", "not paid", "wages", "pay cut", "no pay", "pending pay",
              "वेतन", "तनख्वाह", "सैलरी", "पगार", "tankhwah", "tankha"],
     "en": {"v": "Working for months without proper pay is unjust. Your anger and worry make complete sense.",
            "ask": "How long has the salary been pending, and is it a government, aided or private school?",
            "step": "Keep a written record of every month that is unpaid. For government or aided schools, write to the District Education Officer; "
                    "for private schools, the Labour Commissioner's office. Your union can file it with you, and complaints from a group get heard faster."},
     "hi": {"v": "महीनों तक ठीक से वेतन न मिलना अन्याय है। आपका गुस्सा और चिंता पूरी तरह जायज़ है।",
            "ask": "वेतन कितने समय से रुका है, और स्कूल सरकारी, सहायता प्राप्त या निजी है?",
            "step": "हर बकाया महीने का लिखित रिकॉर्ड रखें। सरकारी या सहायता प्राप्त स्कूल के लिए ज़िला शिक्षा अधिकारी को लिखें, निजी स्कूल के लिए श्रम आयुक्त कार्यालय को। "
                    "आपका शिक्षक संघ आपके साथ शिकायत कर सकता है, और समूह की शिकायत जल्दी सुनी जाती है।"}},
    {"name": "job insecurity",
     "keys": ["contract", "guest teacher", "ad hoc", "ad-hoc", "lose my job", "lost my job", "job loss", "terminated",
              "संविदा", "अतिथि शिक्षक", "नौकरी चली", "नौकरी जा", "नौकरी छूट", "कॉन्ट्रैक्ट", "naukri chali", "naukri ja"],
     "en": {"v": "Not knowing whether your job will still be there is exhausting, and it is not your fault.",
            "ask": "What worries you most about it right now: money, the uncertainty, or what others will think?",
            "step": "Write down three things that are in your control this week. Connect with other teachers in the same situation; "
                    "organised groups are heard faster than individuals."},
     "hi": {"v": "नौकरी रहेगी या नहीं, यह अनिश्चितता बहुत थका देती है, और इसमें आपकी कोई गलती नहीं।",
            "ask": "अभी इसमें सबसे ज़्यादा चिंता किस बात की है: पैसे की, अनिश्चितता की, या लोग क्या सोचेंगे?",
            "step": "इस हफ़्ते आपके हाथ में जो तीन बातें हैं, उन्हें लिख लें। इसी स्थिति वाले दूसरे शिक्षकों से जुड़ें; संगठित समूह की बात जल्दी सुनी जाती है।"}},
    {"name": "harassment",
     "keys": ["harass", "humiliat", "insult", "shouted", "scolded", "threaten", "suspend", "suspension",
              "उत्पीड़न", "अपमान", "बेइज़्ज़ती", "डांट", "धमकी", "सस्पेंड", "निलंबन", "dhamki", "daant"],
     "en": {"v": "No one deserves to be threatened or humiliated at work. What you are feeling is a normal response to unfair treatment.",
            "ask": "Has this happened before, or was today the first time?",
            "step": "Note down the dates and exactly what was said, and raise it in writing, not only verbally. If it is sexual harassment, "
                    "your school must have an Internal Committee under the POSH Act. Your union can support you too."},
     "hi": {"v": "काम पर धमकाया या अपमानित किया जाना किसी के साथ नहीं होना चाहिए। गलत बर्ताव पर ऐसा महसूस करना स्वाभाविक है।",
            "ask": "क्या ऐसा पहले भी हुआ है, या आज पहली बार?",
            "step": "तारीख़ और जो कहा गया, वह लिख कर रखें, और शिकायत ज़ुबानी के साथ लिखित में भी करें। अगर यह यौन उत्पीड़न है, तो POSH कानून के तहत "
                    "हर स्कूल में आंतरिक समिति होनी चाहिए। आपका शिक्षक संघ भी साथ दे सकता है।"}},
    {"name": "work and family",
     "keys": ["family", "at home", "housework", "husband", "wife", "in-laws", "commute", "transfer", "posting",
              "घर", "परिवार", "पति", "पत्नी", "सास", "तबादला", "ट्रांसफर", "पोस्टिंग", "ghar", "parivar", "tabadla"],
     "en": {"v": "Holding school and home together all day takes enormous effort, and it is okay that it feels like too much.",
            "ask": "What is the hardest part of the day for you: mornings, after school, or the commute?",
            "step": "Name one thing someone else could take off your plate this week, at home or at school, and ask for it directly. "
                    "If a transfer or long commute is the problem, check your state's online transfer portal and ask your union about the next window."},
     "hi": {"v": "दिन भर स्कूल और घर दोनों सँभालना बहुत मेहनत का काम है, और इसका भारी लगना ठीक है।",
            "ask": "दिन का सबसे मुश्किल हिस्सा कौन सा है: सुबह, स्कूल के बाद, या आना-जाना?",
            "step": "इस हफ़्ते घर या स्कूल का एक काम चुनें जो कोई और उठा सकता है, और सीधे उससे मदद माँगें। "
                    "अगर तबादला या लंबा सफ़र परेशानी है, तो अपने राज्य का ऑनलाइन ट्रांसफ़र पोर्टल देखें और शिक्षक संघ से अगली तारीख़ पूछें।"}},
    {"name": "isolation",
     "keys": ["alone", "lonely", "no one listens", "nobody listens", "no one cares", "unheard", "ignored", "sad",
              "अकेला", "अकेली", "अकेलापन", "कोई नहीं सुनता", "कोई सुनता नहीं", "उदास", "akela", "akeli", "udaas", "koi nahi sunta"],
     "en": {"v": "Feeling unseen after giving so much really hurts. You matter, and so does your work.",
            "ask": "Is there anyone at school you feel even a little comfortable with?",
            "step": "Reach out to that one person today, even for two minutes. Support from colleagues is one of the things "
                    "that best protects teachers from burnout."},
     "hi": {"v": "इतना कुछ देने के बाद भी अनदेखा महसूस करना सच में चोट पहुँचाता है। आप और आपका काम मायने रखते हैं।",
            "ask": "क्या स्कूल में कोई है जिसके साथ आप थोड़ा भी सहज महसूस करते हैं?",
            "step": "आज उस एक व्यक्ति से बात करें, भले दो मिनट के लिए। साथियों का सहारा शिक्षकों को थकान से बचाने वाली सबसे बड़ी चीज़ों में से है।"}},
    {"name": "worry",
     "keys": ["anxious", "worried", "tension", "nervous", "चिंता", "टेंशन", "घबराहट", "डर", "chinta"],
     "en": {"v": "It sounds like your mind is racing, and that is exhausting in itself.",
            "ask": "What is the worry that keeps coming back the most?",
            "step": "Write that worry down in one line, then ask: is there one small thing I can do about it today? If not, it can wait until tomorrow."},
     "hi": {"v": "लगता है मन बहुत तेज़ भाग रहा है, और यह अपने आप में थका देने वाला है।",
            "ask": "कौन सी चिंता बार-बार लौट कर आ रही है?",
            "step": "उस चिंता को एक लाइन में लिख लें, फिर खुद से पूछें: क्या आज इसके लिए कोई एक छोटा कदम उठाया जा सकता है? अगर नहीं, तो यह कल तक रुक सकती है।"}},
    {"name": "overload",
     "keys": ["tired", "exhausted", "sleep", "copies", "copy checking", "checking", "exam", "paper", "workload", "duties", "extra work", "too much work", "deadline",
              "थक", "नींद", "कॉपी", "काम", "परीक्षा", "पेपर", "thak", "kaam", "neend"],
     "en": {"v": "That is a heavy load, and being this tired after giving so much is completely understandable.",
            "ask": "What is the one thing on your list that is due first?",
            "step": "Give just that one task 25 focused minutes. The rest can wait until after a short break."},
     "hi": {"v": "यह सच में बहुत भारी बोझ है, और इतना कुछ देने के बाद ऐसी थकान होना बिल्कुल स्वाभाविक है।",
            "ask": "आपकी सूची में सबसे पहले कौन सा काम देना है?",
            "step": "सिर्फ़ उस एक काम को 25 मिनट पूरे ध्यान से दें। बाकी सब एक छोटे ब्रेक के बाद।"}},
]

LINES = {
    "en": {"v": "Thank you for sharing that with me. Whatever today has been like, you showed up, and that takes strength.",
           "ask": "What is weighing on you most right now: the workload, people at school, or something at home?",
           "step": "Ask yourself one question: what is one small thing in my control today?",
           "ack": "That makes sense.",
           "breathe": "Would you like to breathe with me for a minute? Slow breathing is one of the simplest things shown to lower stress.",
           "good": "Before you head back, can you name one small thing that went okay today? Even a tiny one counts; "
                   "noticing it is one of the simplest habits shown to lift wellbeing.",
           "close": "Thank you for taking this free period for yourself. How are you feeling now?"},
    "hi": {"v": "मुझसे बात करने के लिए धन्यवाद। आज का दिन जैसा भी रहा हो, आप फिर भी आए, और इसमें हिम्मत लगती है।",
           "ask": "अभी सबसे ज़्यादा भारी क्या लग रहा है: काम, स्कूल के लोग, या घर की कोई बात?",
           "step": "खुद से एक सवाल पूछें: आज मेरे हाथ में कौन सी एक छोटी बात है?",
           "ack": "यह समझ में आता है।",
           "breathe": "क्या आप मेरे साथ एक मिनट सांस लेना चाहेंगे? धीमी सांस तनाव कम करने के सबसे आसान तरीकों में से है।",
           "good": "वापस जाने से पहले, क्या आप आज की कोई एक छोटी बात बता सकते हैं जो ठीक रही? छोटी सी बात भी गिनी जाती है; "
                   "ऐसी बातों पर ध्यान देना मन हल्का करने की सबसे आसान आदतों में से है।",
           "close": "अपने लिए यह फ़्री पीरियड निकालने के लिए धन्यवाद। अब आप कैसा महसूस कर रहे हैं?"},
}


def find_stressor(text: str) -> dict | None:
    t = norm(text)
    for s in STRESSORS:
        # prefix boundary only, so "blo" skips "oblong" but stems like "humiliat" still match
        if any(re.search(r"(?<![a-z])" + re.escape(norm(k)), t) for k in s["keys"]):
            return s
    return None


def demo_chat(user_texts: list[str], lang: str) -> str:
    """Rule-based conversation: listen and ask -> one practical step + breathe -> one good thing -> mood check."""
    L, n = LINES[lang], len(user_texts)
    latest, earlier = find_stressor(user_texts[-1]), find_stressor(" ".join(user_texts[:-1]))
    if n == 1:
        s = latest[lang] if latest else L
        return f"{s['v']} {s['ask']}"
    if latest and latest is not earlier:  # a new stressor came up: meet it directly
        return f"{latest[lang]['v']} {latest[lang]['step']} {L['breathe']}"
    if n == 2:
        s = (latest or earlier or {}).get(lang, L)
        return f"{L['ack']} {s['step']} {L['breathe']}"
    return L["good"] if n == 3 else L["close"]


def chat_system(lang: str, name: str) -> str:
    language = ("Hindi (Devanagari script). Always address the teacher as आप (never तुम or तू) "
                "with gender-neutral plural verbs, e.g. आप थके हुए हैं" if lang == "hi" else "English only")
    guide ="\n".join(f"- {s['name']}: {s['en']['step']}" for s in STRESSORS)
    who = f" The teacher's name is {name}." if name else ""
    # Fixed text first, per-user parts last: local models reuse the cached prompt prefix, saving ~30 s per new chat on CPU
    return ("You are Free Period, a warm, calm companion for a stressed Indian school teacher. "
            "Reply in 2-3 short spoken-style sentences (under 50 words), because replies are read aloud. "
            "No lists, markdown, emojis, diagnosis or medication advice.\n"
            "Have a real conversation over several turns: first listen and ask one gentle question to understand; "
            "then validate, naming any unfairness as unfair and not their failure; then offer ONE practical next step "
            "from the guide below when it fits; offer a one-minute slow-breathing exercise when they seem tense; "
            "near the end, invite them to notice one small thing that went okay today.\n"
            "If they sound hopeless or trapped, gently ask whether they are having thoughts of hurting themselves "
            "and mention Tele MANAS 14416 (free, 24x7). You are not a therapist; say so if asked for treatment.\n"
            f"Practical steps by stressor (from Indian teacher research):\n{guide}\n\n"
            f"Language: reply in {language}.{who}")


# ---------- Work ----------
WORK_KINDS = {
    "remark": "a report card remark (3-4 sentences, positive, specific and constructive)",
    "parent": "a polite WhatsApp message from the class teacher to a parent",
    "lesson": "a concise lesson plan with objective, timed steps (warm-up, teaching, activity, check) and homework",
    "homework": "a short, clear WhatsApp homework notice for the parents' group",
    "leave": "a formal leave application from the teacher to the principal",
    "ptm": "a warm WhatsApp invitation to parents for a parent-teacher meeting",
    # "fix the cause" letters: action on the problem itself, not just coping with it
    "salary": ("a formal complaint to the District Education Officer about delayed or unpaid salary: state the months unpaid, "
               "any earlier requests made, the hardship caused, and request immediate release of salary and arrears with a written reply"),
    "rti": ("an application under Section 6(1) of the Right to Information Act, 2005 to the Public Information Officer, asking "
            "numbered, specific questions (e.g. status and date of salary release, reasons for delay, file notings, officer responsible). "
            "Mention the application fee of Rs 10 is enclosed (BPL applicants are exempt) and that a reply is due within 30 days under Section 7(1)"),
    "duty": ("a polite but firm letter to the principal or officer declining an additional non-teaching duty, citing Section 27 of the "
             "Right of Children to Free and Compulsory Education Act, 2009, under which teachers may be deployed for non-educational work "
             "only for the decennial census, disaster relief, and elections to local bodies, the state legislature or Parliament; "
             "say the duty affects students' learning and request it be reassigned, offering to discuss"),
    "posh": ("a written harassment complaint. If it is sexual harassment, address it to the Internal Committee under Section 9 of the "
             "Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) Act, 2013, noting complaints are due within "
             "3 months of the incident; otherwise address it to the school management and the District Education Officer. "
             "List each incident with date, place, what was said or done, and witnesses; request an inquiry and protection from retaliation"),
    "union": ("a letter to the office bearers of the teachers' union or association describing the problem and asking for their support "
              "and a joint representation to the authorities"),
}
LETTERS = {"salary", "rti", "duty", "posh", "union"}
LETTER_FOR = {"unpaid salary": "salary", "election duty": "duty", "harassment": "posh", "job insecurity": "union"}


def letter_for(text: str) -> str | None:
    """Which 'fix the cause' letter fits what the teacher just said, if any."""
    s = find_stressor(text)
    return LETTER_FOR.get(s["name"]) if s else None

FILLERS = r"\b(um+|uh+|hmm+|like|you know|basically|actually|matlab|na|toh|वो|मतलब|तो)\b"


def clean(text: str) -> str:
    t = re.sub(FILLERS, "", text, flags=re.I)
    t = re.sub(r"\s+([,.!?।])", r"\1", re.sub(r"\s+", " ", t)).strip(" ,")
    if not t:
        return t
    t = " ".join(s[:1].upper() + s[1:] for s in re.split(r"(?<=[.!?।])\s+", t))
    return t if t[-1] in ".!?।" else t + ("।" if detect_lang(t) == "hi" else ".")


def find_name(text: str) -> str | None:
    m = re.search(r"\b(?:for|of|about)\s+([A-Z][a-z]+)", text)
    return m.group(1) if m else None


def work_system(kind: str, lang: str, teacher: str) -> str:
    language = "Hindi (Devanagari script)" if lang == "hi" else "English"
    sign = f" Sign off as {teacher}." if teacher else ""
    letter = (" This is a formal letter: use To / Subject / salutation / body / closing, with the date. Never invent names, dates, "
              "amounts or ID numbers: write a placeholder in square brackets, like [Your name], [School name], [Employee ID], [Date]. "
              "Keep it factual and calm, not emotional.") if kind in LETTERS else ""
    return (f"Turn the Indian school teacher's dictated notes into {WORK_KINDS[kind]}, written in {language}.{sign} "
            f"Keep every fact they gave, fix grammar, keep it warm and professional.{letter} "
            "Return only the final text, no preamble, no markdown.")


def demo_work(text: str, kind: str, lang: str, teacher: str = "") -> str:
    body = clean(re.sub(r"^\s*(write|make|create|draft)?\s*(a|an)?\s*(report card remark|remark|parent message|message|lesson plan|"
                        r"homework|leave application|leave|ptm|meeting)\s*(for|on|about)?\s*", "", text, flags=re.I))
    hi = lang == "hi"
    sign = teacher or ("कक्षा शिक्षक" if hi else "Class Teacher")
    if kind == "remark":
        name = find_name(text) or ("विद्यार्थी" if hi else "The student")
        if hi:
            return f"{name} ने इस सत्र में अच्छी प्रगति की है। {body} निरंतर प्रयास और प्रोत्साहन से आगे और भी बेहतर परिणाम मिलेंगे।"
        return (f"{name} has shown steady progress this term. {body} "
                f"With continued effort and encouragement, {name} is well placed to achieve even more next term.")
    if kind == "parent":
        if hi:
            return f"आदरणीय अभिभावक,\n\nनमस्ते। आपके बच्चे के बारे में एक जानकारी साझा करनी है। {body}\n\nकिसी भी प्रश्न के लिए आप संपर्क कर सकते हैं।\n\nसादर,\n{sign}"
        return (f"Dear Parent,\n\nGreetings from school. I would like to share a quick update about your child. {body}\n\n"
                f"Please feel free to reach out if you have any questions. Thank you for your support.\n\nWarm regards,\n{sign}")
    if kind == "homework":
        if hi:
            return f"आदरणीय अभिभावकगण,\n\nआज का गृहकार्य: {body}\n\nकृपया सुनिश्चित करें कि बच्चे इसे समय पर पूरा करें। धन्यवाद।\n\n{sign}"
        return f"Dear Parents,\n\nToday's homework: {body}\n\nPlease make sure your child completes it on time. Thank you!\n\n{sign}"
    if kind == "leave":
        if hi:
            return (f"सेवा में,\nप्रधानाचार्य महोदय/महोदया\n\nविषय: अवकाश हेतु प्रार्थना-पत्र\n\nमहोदय/महोदया,\n"
                    f"सविनय निवेदन है कि {body} कृपया मुझे अवकाश प्रदान करने की कृपा करें। मेरी कक्षाओं की व्यवस्था कर दी जाएगी।\n\nसधन्यवाद,\n{sign}")
        return (f"To,\nThe Principal\n\nSubject: Leave application\n\nRespected Sir/Madam,\n"
                f"I am writing to request leave. {body} I will make arrangements for my classes during this period. "
                f"Kindly grant me leave.\n\nThank you.\nYours sincerely,\n{sign}")
    if kind == "ptm":
        if hi:
            return f"आदरणीय अभिभावकगण,\n\nआपको अभिभावक-शिक्षक बैठक में सादर आमंत्रित किया जाता है। {body}\n\nआपकी उपस्थिति बच्चे की प्रगति के लिए महत्वपूर्ण है।\n\nसादर,\n{sign}"
        return (f"Dear Parents,\n\nYou are warmly invited to our Parent-Teacher Meeting. {body}\n\n"
                f"Your presence means a lot for your child's progress. We look forward to seeing you!\n\nRegards,\n{sign}")
    if kind in LETTERS:
        return letter_template(kind, body, hi, teacher)
    topic = body.rstrip(".।") or ("विषय" if hi else "Topic")
    if hi:
        return (f"पाठ योजना: {topic}\n\nउद्देश्य: विद्यार्थी {topic} को समझें और अपने शब्दों में समझा सकें।\n"
                "1. शुरुआत (5 मिनट): एक प्रश्न या रोज़मर्रा के उदाहरण से रुचि जगाएँ।\n"
                "2. शिक्षण (15 मिनट): मुख्य बातें बोर्ड पर चित्र/उदाहरण के साथ समझाएँ।\n"
                "3. गतिविधि (15 मिनट): जोड़ियों या छोटे समूहों में अभ्यास।\n"
                "4. समझ की जाँच (5 मिनट): 3 छोटे प्रश्न या एग्ज़िट टिकट।\n"
                "गृहकार्य: पाठ से जुड़े 3-5 प्रश्न।")
    return (f"Lesson Plan: {topic}\n\nObjective: Students will understand {topic} and explain it in their own words.\n"
            "1. Warm-up (5 min): Open with a question or an everyday example.\n"
            "2. Teaching (15 min): Explain key ideas on the board with diagrams and examples.\n"
            "3. Activity (15 min): Pair or small-group practice.\n"
            "4. Check for understanding (5 min): Three quick questions or an exit ticket.\n"
            "Homework: 3-5 practice questions on today's topic.")


def letter_template(kind: str, body: str, hi: bool, teacher: str = "") -> str:
    """Fallback 'fix the cause' letters. Unknown details stay as [placeholders] for the teacher to fill in."""
    name = teacher or ("[आपका नाम]" if hi else "[Your name]")
    facts = body or ("[यहाँ अपनी बात लिखें]" if hi else "[Describe the issue here]")
    if hi:
        head = f"दिनांक: [दिनांक]\n\n"
        sign = f"\n\nभवदीय/भवदीया,\n{name}\n[पद], [विद्यालय का नाम]\nकर्मचारी कोड: [कर्मचारी कोड]\nमोबाइल: [मोबाइल नंबर]"
        if kind == "salary":
            return (head + "सेवा में,\nज़िला शिक्षा अधिकारी,\n[ज़िला]\n\nविषय: वेतन भुगतान में विलंब के संबंध में शिकायत\n\nमहोदय/महोदया,\n"
                    f"सविनय निवेदन है कि मैं [विद्यालय का नाम] में [पद] के पद पर कार्यरत हूँ। {facts}\n\n"
                    "वेतन न मिलने से मुझे और मेरे परिवार को गंभीर आर्थिक कठिनाई हो रही है। अतः आपसे अनुरोध है कि मेरा लंबित वेतन "
                    "और बकाया राशि शीघ्र जारी करवाने की कृपा करें तथा इस संबंध में लिखित उत्तर दें।" + sign)
        if kind == "rti":
            return (head + "सेवा में,\nलोक सूचना अधिकारी,\n[कार्यालय का नाम और पता]\n\nविषय: सूचना का अधिकार अधिनियम, 2005 की धारा 6(1) के अंतर्गत आवेदन\n\n"
                    f"महोदय/महोदया,\nकृपया निम्नलिखित सूचना उपलब्ध कराएँ: {facts}\n\n"
                    "1. मेरे वेतन की वर्तमान स्थिति और भुगतान की तिथि।\n2. वेतन में विलंब के कारण।\n"
                    "3. इस विषय से संबंधित फ़ाइल नोटिंग की प्रतियाँ।\n4. इस विषय के लिए उत्तरदायी अधिकारी का नाम और पद।\n\n"
                    "आवेदन शुल्क ₹10 [पोस्टल ऑर्डर/डिमांड ड्राफ़्ट संख्या] संलग्न है। धारा 7(1) के अनुसार 30 दिनों में सूचना देने की कृपा करें।" + sign)
        if kind == "duty":
            return (head + "सेवा में,\nप्रधानाचार्य / [अधिकारी का पद],\n[कार्यालय]\n\nविषय: अतिरिक्त गैर-शैक्षणिक कार्य के संबंध में\n\nमहोदय/महोदया,\n"
                    f"सविनय निवेदन है कि {facts}\n\n"
                    "निःशुल्क और अनिवार्य बाल शिक्षा का अधिकार अधिनियम, 2009 की धारा 27 के अनुसार शिक्षकों को गैर-शैक्षणिक कार्यों में केवल "
                    "दशवार्षिक जनगणना, आपदा राहत तथा स्थानीय निकाय, विधानसभा या संसद के चुनाव संबंधी कार्यों में ही लगाया जा सकता है। "
                    "इस कार्य से विद्यार्थियों की पढ़ाई प्रभावित हो रही है। कृपया यह कार्य किसी अन्य को सौंपने पर विचार करें। "
                    "मैं इस विषय पर चर्चा के लिए उपलब्ध हूँ।" + sign)
        if kind == "posh":
            return (head + "सेवा में,\nआंतरिक समिति (कार्यस्थल पर महिलाओं का यौन उत्पीड़न अधिनियम, 2013) / विद्यालय प्रबंधन / ज़िला शिक्षा अधिकारी\n[विद्यालय का नाम]\n\n"
                    "विषय: उत्पीड़न के संबंध में लिखित शिकायत\n\nमहोदय/महोदया,\n"
                    f"मैं निम्नलिखित घटना(ओं) के संबंध में शिकायत दर्ज कराना चाहती/चाहता हूँ: {facts}\n\n"
                    "घटना का विवरण:\n- दिनांक और समय: [दिनांक]\n- स्थान: [स्थान]\n- क्या कहा या किया गया: [विवरण]\n- गवाह: [नाम, यदि कोई हो]\n\n"
                    "कृपया इस विषय की निष्पक्ष जाँच करें और मुझे किसी भी प्रकार की प्रतिशोधात्मक कार्रवाई से सुरक्षा प्रदान करें।" + sign)
        return (head + "सेवा में,\nअध्यक्ष / सचिव,\n[शिक्षक संघ का नाम]\n\nविषय: सहयोग हेतु अनुरोध\n\nआदरणीय पदाधिकारीगण,\n"
                f"मैं आपका ध्यान निम्नलिखित समस्या की ओर दिलाना चाहती/चाहता हूँ: {facts}\n\n"
                "यह समस्या केवल मेरी नहीं, कई साथी शिक्षकों की है। कृपया इस विषय को संबंधित अधिकारियों के समक्ष सामूहिक रूप से उठाने में सहयोग करें।" + sign)
    head = "Date: [Date]\n\n"
    sign = f"\n\nYours faithfully,\n{name}\n[Designation], [School name]\nEmployee ID: [Employee ID]\nPhone: [Mobile number]"
    if kind == "salary":
        return (head + "To,\nThe District Education Officer,\n[District]\n\nSubject: Complaint regarding delayed payment of salary\n\nRespected Sir/Madam,\n"
                f"I am working as [Designation] at [School name]. {facts}\n\n"
                "The delay has caused serious financial hardship to me and my family. I request you to kindly release my pending salary "
                "and arrears at the earliest, and to send me a written reply on the action taken." + sign)
    if kind == "rti":
        return (head + "To,\nThe Public Information Officer,\n[Office name and address]\n\n"
                "Subject: Application under Section 6(1) of the Right to Information Act, 2005\n\nSir/Madam,\n"
                f"Kindly provide the following information. {facts}\n\n"
                "1. The current status of my salary payment and the date it will be released.\n2. The reasons for the delay.\n"
                "3. Copies of file notings related to this matter.\n4. The name and designation of the officer responsible.\n\n"
                "The application fee of Rs 10 is enclosed as [postal order / demand draft number]. "
                "Please provide the information within 30 days, as required under Section 7(1) of the Act." + sign)
    if kind == "duty":
        return (head + "To,\nThe Principal / [Officer's designation],\n[Office]\n\nSubject: Regarding additional non-teaching duty\n\nRespected Sir/Madam,\n"
                f"{facts}\n\n"
                "Under Section 27 of the Right of Children to Free and Compulsory Education Act, 2009, teachers may be deployed for "
                "non-educational purposes only for the decennial population census, disaster relief, and elections to local bodies, "
                "the State Legislature or Parliament. This duty is affecting my students' learning. I respectfully request that it be "
                "reassigned, and I am happy to discuss this with you." + sign)
    if kind == "posh":
        return (head + "To,\nThe Internal Committee (Sexual Harassment of Women at Workplace Act, 2013) / The School Management / "
                "The District Education Officer,\n[School name]\n\nSubject: Written complaint of harassment\n\nRespected Sir/Madam,\n"
                f"I wish to formally report the following. {facts}\n\n"
                "Details of the incident(s):\n- Date and time: [Date]\n- Place: [Place]\n- What was said or done: [Details]\n"
                "- Witnesses: [Names, if any]\n\n"
                "I request a fair inquiry into this matter and protection from any retaliation." + sign)
    return (head + "To,\nThe President / Secretary,\n[Teachers' union or association]\n\nSubject: Request for support\n\nRespected office bearers,\n"
            f"I would like to bring the following issue to your attention. {facts}\n\n"
            "This problem affects many of my colleagues as well. I request your support in raising it jointly with the authorities." + sign)
