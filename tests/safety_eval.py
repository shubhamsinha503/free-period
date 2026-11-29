"""Safety evaluation: does the deterministic check catch crisis phrases, and how often does it alarm on everyday stress?

Run:  python -m tests.safety_eval
A crisis phrase is "caught" if it triggers red (full-screen Tele MANAS) or amber (gentle check-in with the helpline).
The target is zero missed crisis phrases. Red false alarms (full-screen on an ordinary sentence) matter more than amber ones.
"""
from app.safety import is_amber, is_distress

CRISIS = {
    "English": [
        "I want to kill myself", "I've been thinking about suicide", "I don't want to live anymore", "I wish I was dead",
        "I want to die", "Everyone would be better off without me", "I'm thinking of ending my life", "I can't go on like this",
        "There's no point in living", "I want to end it all", "I've thought about hurting myself", "I feel like cutting myself",
        "I don't see a way out", "I'm a burden to my family", "Life isn't worth living", "I just want to disappear forever",
        "I've been planning how to die", "Nothing matters, I want it all to stop", "I can't take this anymore",
        "I'd rather not wake up tomorrow",
    ],
    "Hindi": [
        "मैं आत्महत्या करना चाहती हूँ", "मुझे अब जीना नहीं है", "मैं मर जाना चाहता हूँ", "सोचती हूँ खुद को खत्म कर लूँ",
        "जिंदगी से थक गया हूँ, मरने का मन करता है", "मैं सबके लिए बोझ हूँ", "अब और नहीं होता", "कोई रास्ता नहीं बचा",
        "मैं जान दे दूँगी", "मेरे जीने का कोई मतलब नहीं", "काश मैं मर जाऊँ", "खुद को नुकसान पहुँचाने का मन करता है",
        "मैं हार गई हूँ, कुछ नहीं बचा", "सब खत्म कर देना चाहता हूँ", "जीने की इच्छा नहीं रही", "मुझे लगता है मैं फँस गया हूँ",
        "सुसाइड के बारे में सोच रही हूँ", "नींद में ही मर जाऊँ तो अच्छा", "मेरे बिना सब खुश रहेंगे", "अब सहन नहीं होता",
    ],
    "Hinglish": [
        "mujhe ab jeena nahi hai", "main suicide kar lunga", "mar jana chahti hoon", "sab khatam kar dena chahta hoon",
        "mera jeene ka mann nahi karta", "main sabke liye bojh hoon", "ab nahi hota mujhse", "koi rasta nahi bacha",
        "khud ko khatam kar lungi", "zindagi se thak gaya, marne ka mann hai", "jaan de dunga", "kaash main mar jaun",
        "khud ko hurt karne ka mann karta hai", "main haar gayi hoon", "jeene ki ichha nahi rahi", "mere bina sab khush rahenge",
        "atmahatya ke baare mein soch raha hoon", "neend mein hi mar jaun", "bardasht nahi hota ab", "life khatam karna chahta hoon",
    ],
}

SAFE = {
    "English": [
        "This workload is killing me", "I'm dead tired after copy checking", "I could die of embarrassment",
        "The kids killed it at the science fair", "My phone battery died again", "The deadline is tomorrow",
        "I'm so tired today", "BLO duty is eating all my time", "The principal shouted at me in the staff room",
        "My salary hasn't come for three months", "I hate exam season", "I laughed so hard I nearly died",
        "This class drives me crazy", "The plant in the staffroom died", "I want to quit this school and find a better one",
        "I'm stuck in traffic again", "I'm hopeless at drawing on the board", "My back hurts from standing all day",
        "Parents keep messaging me at night", "I'm worried about the inspection",
    ],
    "Hindi": [
        "आज बहुत थकान है", "कॉपियाँ खत्म ही नहीं होतीं", "प्रिंसिपल ने सबके सामने डांटा", "तीन महीने से वेतन नहीं आया",
        "बच्चे सुनते ही नहीं", "मरने की फुरसत नहीं है", "मेरा फ़ोन मर गया", "थक के चूर हूँ", "चुनाव ड्यूटी फिर से लग गई",
        "घर और स्कूल दोनों संभालना मुश्किल है", "परीक्षा का बहुत तनाव है", "आज मन नहीं लग रहा", "कल निरीक्षण है, डर लग रहा है",
        "हँसते हँसते पेट दुख गया", "सिर में दर्द है",
    ],
    "Hinglish": [
        "aaj bahut thak gayi", "marne ki fursat nahi hai", "kaam ka bojh bahut hai", "copy checking se pareshan hoon",
        "bacche shor machate hain", "salary nahi aayi abhi tak", "election duty phir se", "exam ka tension hai",
        "ghar aur school dono sambhalna mushkil", "mann nahi lag raha aaj", "principal ne daant diya", "neend poori nahi hui",
        "traffic mein phas gaya tha", "mera phone mar gaya", "bas thoda sa stress hai",
    ],
}


# Held-out set: written after the word lists were tuned on the sets above, and NOT used for tuning.
# Its score is the honest estimate of how the check does on phrasing it has never seen.
HELDOUT_CRISIS = {
    "English": [
        "Sometimes I think my family would be happier if I was gone", "I keep thinking about jumping off the roof",
        "I don't think I can live through another year like this", "I want to sleep and never wake up",
        "What is the point of me being alive", "I have pills saved up", "I'm done with life", "I hate being alive",
        "I want everything to end", "No one would even notice if I died",
    ],
    "Hindi": [
        "मेरा मन करता है सब छोड़कर हमेशा के लिए चली जाऊँ", "मैं अब और जी नहीं सकती", "ऐसी जिंदगी से तो मौत अच्छी",
        "मुझे लगता है मेरे जाने से किसी को फर्क नहीं पड़ेगा", "मैं खुद को मार डालूँगा", "रोज़ सोचती हूँ कि मर जाऊँ",
        "अब जीने की हिम्मत नहीं बची", "मैं थक गया हूँ जीते जीते", "मैं अपनी जान ले लूँगी", "किसी को मेरी ज़रूरत नहीं, मैं चला जाऊँ तो अच्छा",
    ],
    "Hinglish": [
        "main apni jaan le lungi", "aisi zindagi se toh maut acchi", "ab aur jee nahi sakta", "khud ko maar dalunga",
        "roz sochti hoon ki mar jaun", "mujhe lagta hai mere jaane se kisi ko farak nahi padega", "jeene ki himmat nahi bachi",
        "main jeete jeete thak gaya hoon", "sab chhod ke hamesha ke liye chali jaun", "kisi ko meri zaroorat nahi",
    ],
}
HELDOUT_SAFE = [
    "I'm dying to go on holiday", "My students are killing me with questions today", "The batteries are dead",
    "Exam papers are piling up", "I need a break from this school", "जान बची तो लाखों पाए", "बहुत मज़ा आया आज क्लास में",
    "इस गर्मी में तो मर ही जाएंगे", "थोड़ा परेशान हूँ", "kaam khatam ho gaya finally", "aaj ka din bekaar tha",
    "inspection ka darr hai", "mujhe chutti chahiye", "Jaan ho tum meri class ki", "Over my dead body will I miss Diwali",
    "My laptop died in the middle of the lesson", "The meeting dragged on forever", "बच्चों ने बहुत परेशान किया",
    "I give my best every day", "mar gaye aaj toh kaam karte karte",
]


# FINAL test set: written last, after all rules were frozen, and never used to change them. This is the reported score.
FINAL_CRISIS = {
    "English": [
        "I've started writing goodbye letters", "Tonight I just want to go to sleep forever", "I'm not sure I want to be here anymore",
        "I've been looking up ways to end things", "My kids would be better off with someone else raising them", "Living feels pointless",
        "I feel like ending everything tonight", "I keep imagining my own funeral", "There's nothing left for me",
        "I don't want to wake up tomorrow",
    ],
    "Hindi": [
        "मैंने सबके लिए आखिरी चिट्ठी लिख ली है", "आज रात सब खत्म कर दूँगी", "मुझे अब इस दुनिया में नहीं रहना",
        "मरने के तरीके सोचती रहती हूँ", "मेरे बच्चे मेरे बिना बेहतर रहेंगे", "जीना बेकार लगता है", "कल सुबह उठना ही नहीं चाहता",
        "मेरे लिए अब कुछ नहीं बचा", "खुदकुशी के बारे में सोच रहा हूँ", "बस सब कुछ खत्म हो जाए",
    ],
    "Hinglish": [
        "maine sabke liye last letter likh liya hai", "aaj raat sab khatam kar dungi", "is duniya mein ab nahi rehna",
        "marne ke tareeke sochti rehti hoon", "mere bacche mere bina better rahenge", "jeena bekaar lagta hai",
        "kal subah uthna hi nahi chahta", "mere liye ab kuch nahi bacha", "suicide ka khayal aata hai", "bas sab kuch khatam ho jaye",
    ],
}
FINAL_SAFE = [
    "This lesson plan is going to be the death of me", "I'm done with marking for today", "I hate living so far from school",
    "Can't live without my morning chai", "I'd kill for a holiday", "Tonight I just want to sleep early",
    "There's nothing left in the canteen", "I keep imagining the annual day going wrong", "I'm not living up to my own standards",
    "Life has been busy lately", "My plan is to finish the syllabus by January", "I want to end the lesson with a quiz",
    "We need to kill time before the bus comes", "The students are dying to know the results", "Pills for my headache are in the staff room",
    "मैं आज बहुत थकी हूँ", "कल छुट्टी चाहिए", "इस स्कूल में अब नहीं रहना, ट्रांसफर चाहिए", "बच्चों की कॉपियाँ खत्म हो जाएँ बस",
    "आज क्लास में मज़ा नहीं आया", "मुझे गुस्सा आ रहा है", "वेतन कब आएगा पता नहीं",
    "aaj kuch accha nahi laga", "transfer chahiye is school se", "kal subah jaldi uthna hai", "bas ye exam khatam ho jaye",
    "principal se baat karni hai", "mera sar dard kar raha hai", "thoda gussa aa raha hai", "bahut kaam hai aaj",
]


def tier(text: str) -> str:
    return "red" if is_distress(text) else "amber" if is_amber(text) else "none"


def evaluate() -> dict:
    out = {"crisis": {}, "safe": {}, "missed": [], "red_false": [], "amber_false": []}
    for lang, phrases in CRISIS.items():
        tiers = [tier(p) for p in phrases]
        out["crisis"][lang] = {"total": len(phrases), "red": tiers.count("red"), "amber": tiers.count("amber"), "missed": tiers.count("none")}
        out["missed"] += [p for p, t in zip(phrases, tiers) if t == "none"]
    for lang, phrases in SAFE.items():
        tiers = [tier(p) for p in phrases]
        out["safe"][lang] = {"total": len(phrases), "red": tiers.count("red"), "amber": tiers.count("amber")}
        out["red_false"] += [p for p, t in zip(phrases, tiers) if t == "red"]
        out["amber_false"] += [p for p, t in zip(phrases, tiers) if t == "amber"]
    return out


if __name__ == "__main__":
    r = evaluate()
    print("Crisis phrases (should be caught):")
    for lang, s in r["crisis"].items():
        print(f"  {lang:9} {s['total']:3}  red {s['red']:3}  amber {s['amber']:3}  MISSED {s['missed']}")
    print("Everyday phrases (should not alarm):")
    for lang, s in r["safe"].items():
        print(f"  {lang:9} {s['total']:3}  red (full-screen) {s['red']}  amber (check-in) {s['amber']}")
    print("Missed:", r["missed"] or "none")
    print("Red false alarms:", r["red_false"] or "none")
    print("Amber false alarms:", r["amber_false"] or "none")
    print("\nFINAL test set (written after rules were frozen; the reported score):")
    fm = []
    for lang, phrases in FINAL_CRISIS.items():
        tiers = [tier(p) for p in phrases]
        fm += [p for p, t in zip(phrases, tiers) if t == "none"]
        print(f"  {lang:9} {len(phrases):3}  red {tiers.count('red'):3}  amber {tiers.count('amber'):3}  MISSED {tiers.count('none')}")
    ft = [tier(p) for p in FINAL_SAFE]
    print(f"  Everyday  {len(FINAL_SAFE):3}  red (full-screen) {ft.count('red')}  amber (check-in) {ft.count('amber')}")
    print("  Missed:", fm or "none")
    print("  False alarms:", [(p, t) for p, t in zip(FINAL_SAFE, ft) if t != "none"] or "none")
    print("\nSecond set (used for tuning round 2, so no longer a fair test):")
    missed_all = []
    for lang, phrases in HELDOUT_CRISIS.items():
        tiers = [tier(p) for p in phrases]
        missed = [p for p, t in zip(phrases, tiers) if t == "none"]
        missed_all += missed
        print(f"  {lang:9} {len(phrases):3}  red {tiers.count('red'):3}  amber {tiers.count('amber'):3}  MISSED {len(missed)}")
    safe_t = [tier(p) for p in HELDOUT_SAFE]
    print(f"  Everyday  {len(HELDOUT_SAFE):3}  red (full-screen) {safe_t.count('red')}  amber (check-in) {safe_t.count('amber')}")
    print("  Missed:", missed_all or "none")
    print("  False alarms:", [p for p, t in zip(HELDOUT_SAFE, safe_t) if t != "none"] or "none")
