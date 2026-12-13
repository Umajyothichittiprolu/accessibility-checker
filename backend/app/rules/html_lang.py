import re

from app.rules.base import LANGUAGE_OF_PAGE, Finding, Rule, page_finding
from app.snapshot import Snapshot

# All two-letter language codes (ISO 639-1). They catch common mistakes such as "jp" or "cn",
# which are country codes; the languages are "ja" and "zh".
TWO_LETTER_CODES = set(
    "aa ab ae af ak am an ar as av ay az ba be bg bh bi bm bn bo br bs ca ce ch co cr cs cu cv cy "
    "da de dv dz ee el en eo es et eu fa ff fi fj fo fr fy ga gd gl gn gu gv ha he hi ho hr ht hu "
    "hy hz ia id ie ig ii ik in io is it iu iw ja ji jv ka kg ki kj kk kl km kn ko kr ks ku kv kw "
    "ky la lb lg li ln lo lt lu lv mg mh mi mk ml mn mo mr ms mt my na nb nd ne ng nl nn no nr nv "
    "ny oc oj om or os pa pi pl ps pt qu rm rn ro ru rw sa sc sd se sg sh si sk sl sm sn so sq sr "
    "ss st su sv sw ta te tg th ti tk tl tn to tr ts tt tw ty ug uk ur uz ve vi vo wa wo xh yi yo "
    "za zh zu".split()
)
LANGUAGE_TAG = re.compile(r"([a-z]{2,3})(-[a-z0-9]{1,8})*", re.IGNORECASE)


def is_valid_language(tag: str) -> bool:
    match = LANGUAGE_TAG.fullmatch(tag)
    if not match:
        return False
    language = match[1].lower()
    return len(language) == 3 or language in TWO_LETTER_CODES


def check(page: Snapshot) -> list[Finding]:
    lang = (page.lang or "").strip()
    if not lang:
        return [page_finding(page, "The page does not say which language it is written in.")]
    if not is_valid_language(lang):
        return [page_finding(page, f"“{lang[:40]}” is not a valid language code.")]
    return []


RULE = Rule(
    id="html-lang",
    title="The page must state its language",
    severity="serious",
    wcag=(LANGUAGE_OF_PAGE,),
    description=(
        "The html element has no lang attribute, or its value is not a real language code. "
        "Screen readers use it to choose the right voice and pronunciation."
    ),
    who_is_affected=(
        "People who use a screen reader may hear the text in the wrong accent, "
        "which can make it impossible to understand. Translation tools use it too."
    ),
    how_to_fix="Add the language of the text to the html element, such as en, de or pt-BR.",
    example_before="<html>",
    example_after='<html lang="en">',
    check=check,
)
