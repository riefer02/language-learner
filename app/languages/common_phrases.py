"""The prebuilt common-phrase reference pack.

This is reference content, not the review deck. A learner can read, hear, and
compare these phrases without adding 90 flashcards to their queue. Saving a row
for review is a separate action.

Each entry has a stable key, a learner-facing English label, a category, and
forms keyed by the conditions the language actually distinguishes:

* Korean: ``polite`` / ``formal`` / ``casual``, addressee is always ``any``.
* Amharic: ``formal`` / ``casual`` plus an addressee (``male`` / ``female`` /
  ``group``). Amharic forms are kept in the item deck instead of duplicated
  here.

Every string is hand-curated starter content and ships ``unchecked``. It is not
native-checked, and no model gets to claim otherwise.
"""

import hashlib
import os

CATEGORY_ORDER = [
    "Greetings",
    "Politeness",
    "Introductions",
    "Repair",
    "Everyday",
    "Food & drink",
    "Getting around",
    "People",
    "Numbers",
    "Core words",
    "Grammar",
    "My lookups",
]

# A phrasebook row is a meaning, not a sentence. These aliases merge a saved
# lookup or deck gloss with the pack label without pretending different
# meanings are the same.
LABEL_ALIASES = {
    "hello": "Hello",
    "hello peace": "Hello",
    "hi": "Hello",
    "good morning": "Good morning",
    "good afternoon": "Good afternoon",
    "good evening": "Good evening",
    "good night": "Good night",
    "how are you": "How are you?",
    "i am fine": "I'm fine",
    "im fine": "I'm fine",
    "it is okay i am fine": "I'm fine",
    "nice to meet you": "Nice to meet you",
    "thank you": "Thank you",
    "thanks": "Thank you",
    "youre welcome": "You're welcome",
    "you are welcome": "You're welcome",
    "please": "Please",
    "sorry": "Sorry",
    "sorry excuse me": "Sorry",
    "excuse me": "Excuse me",
    "yes": "Yes",
    "no": "No",
    "what is your name": "What's your name?",
    "whats your name": "What's your name?",
    "my name is": "My name is…",
    "i am from": "I'm from…",
    "im from": "I'm from…",
    "i am learning korean": "I'm learning Korean",
    "i dont understand": "I don't understand",
    "please speak slowly": "Please speak slowly",
    "please say that again": "Please say that again",
    "how do you say": "How do you say…?",
    "where is the bathroom": "Where's the bathroom?",
    "how much is this": "How much is this?",
    "water please": "Water, please",
    "this one please": "This one, please",
    "it is delicious": "It's delicious",
    "help": "Help!",
}

# (text, romanization) per condition. A missing condition is honest: the
# phrasebook shows the closest form and offers to generate the rest.
_COMMON_KO = [
    (
        "Hello",
        "Greetings",
        "The default polite greeting. Use it with strangers and adults.",
        {
            "polite": ("안녕하세요", "annyeonghaseyo"),
            "formal": ("안녕하십니까", "annyeonghasimnikka"),
            "casual": ("안녕", "annyeong"),
        },
    ),
    (
        "Good morning",
        "Greetings",
        "Korean often just uses 안녕하세요; the literal phrase is textbook.",
        {
            "polite": ("좋은 아침이에요", "joeun achim-ieyo"),
            "formal": ("좋은 아침입니다", "joeun achim-imnida"),
            "casual": ("좋은 아침", "joeun achim"),
        },
    ),
    (
        "Good afternoon",
        "Greetings",
        "Koreans usually just say 안녕하세요; this is the literal phrase.",
        {
            "polite": ("좋은 오후예요", "joeun ohu-yeoyo"),
            "formal": ("좋은 오후입니다", "joeun ohu-imnida"),
            "casual": ("좋은 오후", "joeun ohu"),
        },
    ),
    (
        "Good evening",
        "Greetings",
        "Koreans usually just say 안녕하세요; this is the literal phrase.",
        {
            "polite": ("좋은 저녁이에요", "joeun jeonyeok-ieyo"),
            "formal": ("좋은 저녁입니다", "joeun jeonyeok-imnida"),
            "casual": ("좋은 저녁", "joeun jeonyeok"),
        },
    ),
    (
        "Good night",
        "Greetings",
        "Said to someone going to bed.",
        {
            "polite": ("안녕히 주무세요", "annyeonghi jumuseyo"),
            "formal": ("안녕히 주무십시오", "annyeonghi jumusipsio"),
            "casual": ("잘 자", "jal ja"),
        },
    ),
    (
        "Goodbye (I'm leaving)",
        "Greetings",
        "Said by the person who is leaving.",
        {
            "polite": ("안녕히 계세요", "annyeonghi gyeseyo"),
            "formal": ("안녕히 계십시오", "annyeonghi gyesipsio"),
            "casual": ("잘 있어", "jal isseo"),
        },
    ),
    (
        "Goodbye (you're leaving)",
        "Greetings",
        "Said to the person who is leaving.",
        {
            "polite": ("안녕히 가세요", "annyeonghi gaseyo"),
            "formal": ("안녕히 가십시오", "annyeonghi gasipsio"),
            "casual": ("잘 가", "jal ga"),
        },
    ),
    (
        "How are you?",
        "Greetings",
        None,
        {
            "polite": ("잘 지내세요?", "jal jinaeseyo?"),
            "formal": ("잘 지내십니까?", "jal jinaesimnikka?"),
            "casual": ("잘 지내?", "jal jinae?"),
        },
    ),
    (
        "I'm fine",
        "Greetings",
        "괜찮아요 is more like “I'm okay” or “no thanks”.",
        {
            "polite": ("잘 지내요", "jal jinaeyo"),
            "formal": ("잘 지냅니다", "jal jinaemnida"),
            "casual": ("잘 지내", "jal jinae"),
        },
    ),
    (
        "Nice to meet you",
        "Greetings",
        None,
        {
            "polite": ("만나서 반가워요", "mannaseo bangawoyo"),
            "formal": ("만나서 반갑습니다", "mannaseo bangapseumnida"),
            "casual": ("만나서 반가워", "mannaseo bangawo"),
        },
    ),
    (
        "Thank you",
        "Politeness",
        "감사합니다 is formal polite; 고마워요 is everyday polite.",
        {
            "polite": ("고마워요", "gomawoyo"),
            "formal": ("감사합니다", "gamsahamnida"),
            "casual": ("고마워", "gomawo"),
        },
    ),
    (
        "You're welcome",
        "Politeness",
        "Korean often answers with 괜찮아요 (“it's okay”) instead of a fixed phrase.",
        {
            "polite": ("괜찮아요", "gwaenchanayo"),
            "formal": ("천만에요", "cheonmaneyo"),
            "casual": ("별거 아니야", "byeolgeo aniya"),
        },
    ),
    (
        "Please",
        "Politeness",
        "Attach it to the thing you want: 물 주세요 = water, please.",
        {
            "polite": ("주세요", "juseyo"),
            "formal": ("주십시오", "jusipsio"),
            "casual": ("줘", "jwo"),
        },
    ),
    (
        "Sorry",
        "Politeness",
        None,
        {
            "polite": ("죄송해요", "joesonghaeyo"),
            "formal": ("죄송합니다", "joesonghamnida"),
            "casual": ("미안해", "mianhae"),
        },
    ),
    (
        "Excuse me",
        "Politeness",
        "저기요 gets attention; 실례합니다 is for interrupting or apologising.",
        {
            "polite": ("저기요", "jeogiyo"),
            "formal": ("실례합니다", "sillyehamnida"),
            "casual": ("저기", "jeogi"),
        },
    ),
    (
        "Yes",
        "Politeness",
        "Also used to show you are listening.",
        {
            "polite": ("네", "ne"),
            "formal": ("예", "ye"),
            "casual": ("응", "eung"),
        },
    ),
    (
        "No",
        "Politeness",
        None,
        {
            "polite": ("아니요", "aniyo"),
            "formal": ("아닙니다", "animnida"),
            "casual": ("아니", "ani"),
        },
    ),
    (
        "What's your name?",
        "Introductions",
        None,
        {
            "polite": ("이름이 뭐예요?", "ireumi mwoyeyo?"),
            "formal": ("성함이 어떻게 되세요?", "seonghami eotteoke doeseyo?"),
            "casual": ("이름이 뭐야?", "ireumi mwoya?"),
        },
    ),
    (
        "My name is…",
        "Introductions",
        "Fill in your name before the ending.",
        {
            "polite": ("제 이름은 …예요", "je ireumeun …yeyo"),
            "formal": ("제 이름은 …입니다", "je ireumeun …imnida"),
            "casual": ("내 이름은 …야", "nae ireumeun …ya"),
        },
    ),
    (
        "I'm from…",
        "Introductions",
        "Put the place before 에서.",
        {
            "polite": ("저는 …에서 왔어요", "jeoneun …eseo wasseoyo"),
            "formal": ("저는 …에서 왔습니다", "jeoneun …eseo wasseumnida"),
            "casual": ("나는 …에서 왔어", "naneun …eseo wasseo"),
        },
    ),
    (
        "I'm learning Korean",
        "Introductions",
        None,
        {
            "polite": ("한국어를 배우고 있어요", "hangugeoreul baeugo isseoyo"),
            "formal": ("한국어를 배우고 있습니다", "hangugeoreul baeugo isseumnida"),
            "casual": ("나는 한국어를 배우고 있어", "naneun hangugeoreul baeugo isseo"),
        },
    ),
    (
        "I don't understand",
        "Repair",
        None,
        {
            "polite": ("이해가 안 돼요", "ihaega an dwaeyo"),
            "formal": ("이해가 안 됩니다", "ihaega an doemnida"),
            "casual": ("이해가 안 돼", "ihaega an dwae"),
        },
    ),
    (
        "Please speak slowly",
        "Repair",
        None,
        {
            "polite": ("천천히 말해 주세요", "cheoncheonhi malhae juseyo"),
            "formal": ("천천히 말씀해 주십시오", "cheoncheonhi malsseumhae jusipsio"),
            "casual": ("천천히 말해 줘", "cheoncheonhi malhae jwo"),
        },
    ),
    (
        "Please say that again",
        "Repair",
        None,
        {
            "polite": ("다시 한번 말해 주세요", "dasi hanbeon malhae juseyo"),
            "formal": ("다시 한번 말씀해 주십시오", "dasi hanbeon malsseumhae jusipsio"),
            "casual": ("다시 한번 말해 줘", "dasi hanbeon malhae jwo"),
        },
    ),
    (
        "How do you say…?",
        "Repair",
        "Put the word before 은/는.",
        {
            "polite": ("…은/는 한국어로 뭐예요?", "…eun/neun hangugeoro mwoyeyo?"),
            "formal": ("…은/는 한국어로 무엇입니까?", "…eun/neun hangugeoro mueosimnikka?"),
            "casual": ("…은/는 한국어로 뭐야?", "…eun/neun hangugeoro mwoya?"),
        },
    ),
    (
        "Where's the bathroom?",
        "Everyday",
        None,
        {
            "polite": ("화장실이 어디예요?", "hwajangsiri eodiyeyo?"),
            "formal": ("화장실이 어디입니까?", "hwajangsiri eodiimnikka?"),
            "casual": ("화장실이 어디야?", "hwajangsiri eodiya?"),
        },
    ),
    (
        "How much is this?",
        "Everyday",
        None,
        {
            "polite": ("이거 얼마예요?", "igeo eolmayeyo?"),
            "formal": ("이거 얼마입니까?", "igeo eolmaimnikka?"),
            "casual": ("이거 얼마야?", "igeo eolmaya?"),
        },
    ),
    (
        "Water, please",
        "Everyday",
        None,
        {
            "polite": ("물 주세요", "mul juseyo"),
            "formal": ("물 주십시오", "mul jusipsio"),
            "casual": ("물 줘", "mul jwo"),
        },
    ),
    (
        "This one, please",
        "Everyday",
        None,
        {
            "polite": ("이거 주세요", "igeo juseyo"),
            "formal": ("이거 주십시오", "igeo jusipsio"),
            "casual": ("이거 줘", "igeo jwo"),
        },
    ),
    (
        "It's delicious",
        "Everyday",
        None,
        {
            "polite": ("맛있어요", "masisseoyo"),
            "formal": ("맛있습니다", "masisseumnida"),
            "casual": ("맛있어", "masisseo"),
        },
    ),
    (
        "Help!",
        "Everyday",
        None,
        {
            "polite": ("도와주세요", "dowajuseyo"),
            "formal": ("도와주십시오", "dowajusipsio"),
            "casual": ("도와줘", "dowajwo"),
        },
    ),
]

COMMON_PHRASES = {
    "ko": [
        {
            "label": label,
            "category": category,
            "notes": notes,
            "forms": {
                register: {"text": text, "transliteration": roman}
                for register, (text, roman) in forms.items()
            },
        }
        for label, category, notes, forms in _COMMON_KO
    ]
}


def phrasebook_audio_filename(language_code, text):
    """Stable filename so one phrase never needs more than one clip."""
    code = "".join(char for char in str(language_code) if char.isalnum()) or "xx"
    digest = hashlib.sha256(f"{code}\0{text}".encode()).hexdigest()[:12]
    return f"phrase_{code}_{digest}.mp3"


def phrasebook_audio_url(audio_dir, language_code, text):
    """Public URL when a generated pack clip exists and is non-empty."""
    filename = phrasebook_audio_filename(language_code, text)
    try:
        if os.path.getsize(os.path.join(audio_dir, filename)) > 0:
            return f"/static/audio/{filename}"
    except OSError:
        return None
    return None


def all_phrasebook_audio_filenames(audio_dir):
    """Existing pack clips, so ``media-gc`` does not treat them as orphans."""
    filenames = set()
    for code, entries in COMMON_PHRASES.items():
        for entry in entries:
            for form in entry["forms"].values():
                filename = phrasebook_audio_filename(code, form["text"])
                try:
                    if os.path.getsize(os.path.join(audio_dir, filename)) > 0:
                        filenames.add(filename)
                except OSError:
                    continue
    return sorted(filenames)
