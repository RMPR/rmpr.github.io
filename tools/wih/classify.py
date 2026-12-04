"""Decide whether a "Who is hiring?" post offers remote work open to EMEA.

No network, no dependencies: give it the text of one top-level comment and it
returns a label and the phrase that decided it.

Labels, from most to least open:

    WORLDWIDE     remote, no location limit ("remote worldwide", "anywhere")
    EMEA          remote within a region list covering Europe/EMEA/Africa
    TZ            remote, limited by time zone or working hours only
    COUNTRY_EMEA  remote within specific countries, one of them in EMEA
    UNSPECIFIED   remote, but the post never says where
    NO            not remote, or remote only outside EMEA, or not a job

A post with several roles gets the most open label of any of them.

How it works: find every place the post talks about remote work, cut out the
clause around it (headers are split on "|", prose on sentences), and read the
place names, regions and time zones in that clause. The clause decides that
mention; the most open mention decides the post. A few post-wide rules
(e.g. "must be authorized to work in the US") then narrow an unqualified
"remote" down.
"""

import html
import re

ORDER = ["NO", "UNSPECIFIED", "COUNTRY_EMEA", "TZ", "EMEA", "WORLDWIDE"]
RANK = {label: i for i, label in enumerate(ORDER)}

# Labels that make it onto the page by default.
ACCEPTED = ("WORLDWIDE", "EMEA", "TZ")


def _rx(pattern, flags=re.I):
    return re.compile(pattern, flags)


# --- Text clean-up ----------------------------------------------------------


def clean(raw):
    """HN comment HTML to plain text, one paragraph per line."""
    t = re.sub(r"<p>", "\n", raw or "")
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    t = t.replace("–", "-").replace("—", "-").replace(" ", " ")
    return t


# --- Finding remote mentions -------------------------------------------------

REMOTE_WORD = _rx(r"\b(?:remote(?:ly)?|tele-?commut\w*|work(?:ing)? from home|wfh|"
                  r"location[- ]independent|distributed[- ]team|anywhere|worldwide)\b")

# "remote" followed by these is about the product, not about the job.
NOT_JOB_AFTER = _rx(
    r"^[\s-]*(?:sensing|sensor|control\w*|controlled|monitor\w*|access|desktop|"
    r"server\w*|patient\w*|device\w*|location\w*|area\w*|communit\w*|village\w*|"
    r"region\w*|site\w*|update\w*|hand\w*|procedure|call\w*|execution|code|"
    r"api\w*|repo\w*|branch\w*|host\w*|machine\w*|system\w*|camera\w*|car\w*|"
    r"vehicle\w*|operat\w*|pilot\w*|piloted|surgery|care|health\w*|diagnos\w*|"
    r"learning|education|school\w*|classroom\w*|student\w*|tutor\w*|"
    r"inspection\w*|assistance|support\b(?!\s+engineer)|management|config\w*|"
    r"data\b|cache|storage|shell|debug\w*|attestation|signing|wipe|unlock|"
    r"interpreter\w*|meeting\w*|collaboration|team(?:s)?\b(?!\s*(?:member|of|is|are|that|who|in|across|based))|"
    r"worker\w*\b(?!\s*(?:welcome|ok))|work(?:force)?\s+(?:tool|software|platform|product|market|revolution|trend)|"
    r"\-?first\s+(?:compan(?:y|ies)|tool|world)|job\s+board|hiring\s+platform)",
)

# Words just before "anywhere" / "worldwide" that make them about the product.
WORLD_NOT_JOB = _rx(r"(?:customers?|users?|clients?|ships?|deploy\w*|run\w*|available|"
                    r"used|sell\w*|operat\w*|offices?|presence|locations?|millions|"
                    r"people|businesses|companies|brands?|partners|sites)\s+(?:\w+\s+){0,3}$")

NEGATED = _rx(
    r"(?:\bno\s+(?:\w+\s+)?remote\b|\bnot\s+(?:a\s+|open\s+to\s+|offering\s+|considering\s+)?"
    r"(?:fully\s+)?remote\b|\bnon-?remote\b|\bremote\s*(?:work\s*)?(?::|-|=)?\s*(?:no|n/a|not\s+(?:available|possible|an\s+option|offered|considered))\b|"
    r"\bremote\s+(?:is\s+)?not\s+(?:available|possible|an\s+option|offered|considered)|"
    r"\b(?:can(?:no|')t|unable\s+to|don't|do\s+not|won't)\s+(?:\w+\s+){0,3}(?:remote|hire\s+remote|consider\s+remote)|"
    r"\bremote\s+(?:candidates\s+)?(?:will\s+)?not\s+be\s+considered|"
    r"\b(?:currently|temporarily|temporary|initially|for\s+now|during\s+(?:covid|the\s+pandemic|lockdown)\w*)[\s(]+(?:\w+\s+){0,2}remote|"
    r"\bremote\s*(?:/\s*wfh\s*)?(?:\(|,)?\s*(?:for\s+now|temporarily|until|during|while|due\s+to|because\s+of)\b|\bwithout\s+remote|\bremote\s+(?:only\s+)?for\s+(?:exceptional|the\s+right|senior)|\bremote\s+(?:possible\s+)?(?:only\s+)?(?:for|in)\s+exceptional)"
)

PARTIAL = _rx(
    r"(?:\bpart(?:ial(?:ly)?|[- ]time)?\s+remote|\bremote\s+(?:\d|one|two|three|1-2|2-3)\s*(?:days?|x)|"
    r"\b(?:\d|one|two|three)\s+days?\s+(?:a|per|/)\s*week\s+remote|\bremote\s+(?:fridays?|mondays?|days?)\b|"
    r"\bsome\s+remote|\boccasional(?:ly)?\s+remote|\bremote\s+(?:work\s+)?(?:is\s+)?(?:occasionally|sometimes|"
    r"flexib\w+|part\s+of\s+the\s+week)|\bflexible\s+remote|\bremote\s+(?:once|twice)|\bhybrid\b(?!\s*(?:/|or|,)\s*remote)|"
    r"\bwork\s+from\s+home\s+(?:\w+\s+){0,2}(?:days?|fridays?|occasionally|when|as\s+needed))"
)

HEADER_REMOTE_OK = _rx(r"remote|anywhere|worldwide|distributed|wfh|telecommut|work from home", re.I)

# --- Places --------------------------------------------------------------------

WORLD = _rx(
    r"\b(?:worldwide|world-wide|anywhere(?!\s+(?:in|within|across|inside|throughout)\s+(?:the\s+)?(?!world|the\s+world|globe))"
    r"(?![\s,-]+(?:in\s+)?(?:the\s+)?(?:u\.?s\.?a?\b|usa|america|canada|north\s+america|us\b|uk\b|europe|eu\b|emea))|"
    r"global(?=\s*\)|\s*remote|\s*$)|remote[\s,(-]+global(?:ly)?|"
    r"any\s+(?:country|location|time\s*zone|timezone|continent|where)|around\s+the\s+(?:world|globe)|"
    r"all\s+(?:over\s+the\s+world|countries|time\s*zones|timezones|locations)|across\s+the\s+(?:world|globe)|"
    r"location[- ]independent|location\s+agnostic|regardless\s+of\s+(?:\w+\s+)?(?:location|country|where)|"
    r"no\s+(?:location|geographic\w*|country)\s+(?:restrictions?|limits?|requirements?)|"
    r"(?:from|in)\s+(?:most|many|nearly\s+all|almost\s+all)\s+countries|international(?:ly)?(?=\s*\)|\s*remote|\s*$|\s*,|\s+(?:ok|welcome|candidates|applicants|hires))|"
    r"(?:wherever|where\s+ever)\s+(?:you|they)(?:\s+are|'re|\s+live|\s+want|\s+like|\s+choose)?|world\s?wide|"
    r"international(?:\s+too|\s+ok)?\s*[!)]|non-us\s+international|any\s+part\s+of\s+the\s+world|"
    r"planet\s+earth|on\s+the\s+planet|everywhere)"
)

EMEA_REGION = _rx(
    r"\b(?:emea|europe(?:an)?|e\.u\.|eea|"
    r"africa(?:n)?|middle\s+east|mena|nordics?|scandinavia\w*|baltics?|"
    r"european\s+union|schengen)",
)
EMEA_REGION_CS = re.compile(r"\b(?:EU|EMEA|EEA)\b")

EMEA_COUNTRIES = (
    r"uk|u\.k\.|united\s+kingdom|britain|great\s+britain|england|scotland|wales|ireland|"
    r"germany|france|spain|portugal|italy|netherlands|holland|belgium|luxembourg|switzerland|"
    r"austria|poland|czech(?:ia|\s+republic)?|slovakia|hungary|romania|bulgaria|greece|cyprus|"
    r"malta|croatia|slovenia|serbia|bosnia|montenegro|albania|macedonia|kosovo|ukraine|belarus|"
    r"moldova|lithuania|latvia|estonia|finland|sweden|norway|denmark|iceland|russia|turkey|"
    r"israel|uae|dubai|saudi\s+arabia|qatar|egypt|morocco|tunisia|nigeria|kenya|ghana|"
    r"south\s+africa|ethiopia|rwanda|uganda|cameroon|senegal|lebanon|jordan|georgia\s+\(country\)|"
    r"armenia|berlin|london|paris|amsterdam|madrid|barcelona|lisbon|dublin|munich|stockholm|"
    r"copenhagen|oslo|helsinki|zurich|vienna|prague|warsaw|krakow|budapest|bucharest|athens|"
    r"tel\s+aviv|edinburgh|manchester|hamburg|cologne|frankfurt|rotterdam|utrecht|brussels"
)
EMEA_COUNTRY = _rx(r"\b(?:" + EMEA_COUNTRIES + r")\b")

NON_EMEA = (
    r"u\.s\.a?\.?|usa|united\s+states|america(?:n|s)?|north\s+america(?:n)?|n\.?\s?america|"
    r"canada|canadian|mexico|brazil|argentina|chile|colombia|peru|uruguay|latam|latin\s+america|"
    r"south\s+america|central\s+america|india|pakistan|bangladesh|sri\s+lanka|nepal|china|japan|"
    r"korea|taiwan|hong\s+kong|singapore|malaysia|indonesia|philippines|vietnam|thailand|"
    r"australia|new\s+zealand|anz|apac|asia(?:n)?|asia-pacific|oceania|bangalore|bengaluru|mumbai|delhi|hyderabad|pune|chennai|"
    r"california|new\s+york|nyc|texas|florida|washington|oregon|colorado|massachusetts|illinois|"
    r"georgia|virginia|north\s+carolina|ohio|michigan|pennsylvania|arizona|utah|minnesota|"
    r"bay\s+area|sf|san\s+francisco|seattle|boston|chicago|austin|denver|portland|los\s+angeles|la|"
    r"toronto|vancouver|montreal|ontario|quebec|british\s+columbia|"
    r"continental\s+us|lower\s+48|contiguous|domestic|stateside"
)
NON_EMEA_PLACE = _rx(r"\b(?:" + NON_EMEA + r")\b")
# Case-sensitive: "US" but not "us", "NA" but not "na", "CA" for California.
NON_EMEA_CS = re.compile(r"(?<![A-Za-z])(?:US|NA|CA|NY|TX|WA|MA|NYC|SF|LA)(?![A-Za-z])")

TZ = _rx(
    r"(?:\b(?:utc|gmt)\s*[+\-±]\s*\d|\b(?:utc|gmt)\b|time\s*-?zones?|\btz\b|\boverlap\b|"
    r"\b(?:est|edt|pst|pdt|cst|cdt|mst|mdt|cet|cest|eet|bst|aest|ist)\b|\bET\b|\bPT\b|"
    r"\b(?:eastern|pacific|central|mountain)\s+(?:time|standard)|\b(?:east|west)\s+coast\s+(?:hours|time))"
)

# A place followed by "time zone(s)" / "hours" is a time-zone limit, not a residency limit.
PLACE_AS_TZ = _rx(
    r"\b(?:(?:" + NON_EMEA + r"|" + EMEA_COUNTRIES + r"|us|eu|europe(?:an)?|emea|"
    r"eastern|pacific|central|mountain|east|west|east\s+coast|west\s+coast|et|pt|est|pst)[\s/,&+-]*(?:and|or|/)?[\s-]*)+"
    r"(?:time\s*-?zones?|tz|hours|business\s+hours|working\s+hours|time\b|overlap)"
)

# "within 5 hours of New York", "+/- 2h from London", "Europe +-4h", "UK ±1 hour":
# the place is a time-zone anchor, not where you must live.
TZ_OFFSET = _rx(
    r"(?:(?:within|up\s+to|\+\s*/?\s*-|±|plus\s+or\s+minus|max(?:imum)?)\s*(?:a\s+few|few|\d+(?:\.\d)?|one|two|three|four|five|six)\s*"
    r"(?:-\s*)?(?:h\b|hrs?\b|hours?)(?!\s+(?:away|drive|driving|commut|by\s+(?:car|train)))\s*(?:time\s*)?(?:difference|offset|diff)?\s*(?:of|from|to|with|around)?\s*(?:the\s+)?(?:[A-Za-z/.]+\s*){0,3}|"
    r"(?:[A-Za-z/.]+\s+){0,2}(?:\+\s*/?\s*-|±)\s*\d+\s*(?:h\b|hrs?\b|hours?)|"
    r"between\s+(?:utc|gmt)\s*[+-]?\d*\s+and\s+(?:utc|gmt)\s*[+-]?\d*|"
    r"\d+\s*(?:h|hours?)\s+(?:of\s+)?(?:time\s+)?(?:difference|overlap)\s+(?:of|from|with)\s+(?:the\s+)?(?:[A-Za-z/.]+\s*){0,3})"
)

# "Remote (US) or anywhere for the right person" -- soft openings.
SOFT = _rx(r"\b(?:preferred|preferably|ideally|bonus|nice\s+to\s+have|a\s+plus|but\s+not\s+required|but\s+open|"
           r"open\s+to\s+(?:others|other|anyone|candidates\s+elsewhere)|strongly\s+preferred|is\s+a\s+plus)\b")

# --- Post-wide hard limits -------------------------------------------------------

HARD_US = _rx(
    r"(?:(?:must|need\s+to|required\s+to|should|have\s+to)\s+(?:\w+\s+){0,3}(?:be\s+)?(?:located|based|"
    r"resid\w+|live|living|eligible\s+to\s+work|authori[sz]ed\s+to\s+work|legally\s+(?:able|authori[sz]ed)\s+to\s+work)"
    r"\s+(?:\w+\s+){0,2}(?:in|within)\s+(?:the\s+)?(?:" + NON_EMEA + r"|us\b)|"
    r"(?:right|authori[sz]ation|authori[sz]ed|eligib\w+|permit\w*|legally\s+(?:able|allowed))\s+to\s+work\s+in\s+(?:the\s+)?(?:" + NON_EMEA + r"|us\b)|"
    r"(?:us|u\.s\.|american)\s+citizen(?:s|ship)|green\s+card|security\s+clearance|ts/sci|"
    r"(?:us|u\.s\.|usa|american)\s+(?:work\s+)?(?:authori[sz]ation|permits?|visas?|eligibility|persons?|residents?|residency|only|based\s+only)|"
    r"work\s+(?:permit|visa|authori[sz]ation)\s+(?:for|in)\s+(?:the\s+)?(?:u\.?s\.?a?\b|usa|united\s+states|us\b)|"
    r"(?:only|exclusively)\s+(?:hiring\s+|accepting\s+|considering\s+)?(?:in|within|from)\s+(?:the\s+)?(?:" + NON_EMEA + r"|us\b)|"
    r"(?:within|in)\s+(?:the\s+)?(?:us|usa|u\.s\.|united\s+states|canada|north\s+america)\s+only|"
    r"not\s+(?:able|eligible)\s+to\s+hire\s+outside|can\s+only\s+hire\s+(?:in|within|from)|"
    r"(?:need|have|required)\s+to\s+work\s+out\s+of|"
    r"(?:anywhere|remote(?:ly)?)\s+(?:located\s+)?(?:with)?in\s+(?:the\s+)?(?:continental\s+)?(?:u\.?s\.?a?\b|usa|united\s+states|north\s+(?:or\s+south\s+)?america|canada|india|latam|latin\s+america|us\b))"
)
HARD_US_CS = re.compile(r"(?<![A-Za-z])(?:US|U\.S\.|USA)[- ](?i:based|only|residents?|citizens?)(?![A-Za-z])"
                        r"(?!\s+(?i:compan\w+|team\w*|startup|business\w*|firm|customers|clients|working|hours|office\w*|engineering|headquarters|hq|entity|employer|staff|"
                        r"time|teammates|colleagues))|"
                        r"(?i:(?:located|based|live|living|reside)\s+(?:on|in)\s+the\s+(?:east|west)\s+coast)")

# Prose that opens the job to everyone, wherever the remote mention itself sits.
WORLD_PROSE = _rx(
    r"(?:(?:does\s+not|doesn't|don't|do\s+not)\s+(?:matter|care)\s+where\s+you\s+(?:live|are|work|reside|'re)|"
    r"work\s+from\s+(?:wherever|where\s+ever)|(?:wherever|where\s+ever)\s+you(?:'re|\s+are)\s+(?:located|based)|"
    r"(?:candidates|applicants|remote\s+applications)\s+(?:\w+\s+){0,3}(?:from\s+)?(?:anywhere|(?:around|all\s+over|across)\s+the\s+(?:world|globe)|"
    r"everywhere|in\s+any\s+country|worldwide|globally)|"
    r"(?:do|does|doing)\s+(?:these|this|the)\s+(?:jobs?|roles?|work)\s+from\s+anywhere|"
    r"(?:engineers|developers|people|anyone)\s+(?:\w+\s+){0,2}(?:located\s+|based\s+|living\s+)?anywhere\s+(?:in|on)\s+the\s+(?:world|planet|globe)|"
    r"(?:hire|hiring|recruit\w*|welcome|accept\w*|consider\w*|open\s+to)\s+(?:\w+\s+){0,4}(?:from\s+)?"
    r"(?:(?:around|all\s+over|across)\s+the\s+(?:world|globe)|everywhere|anywhere\s+in\s+the\s+world)|"
    r"open\s+to\s+(?:all|any)\s+(?:nationalities|locations|countries|geographies)|location\s+of\s+your\s+choice|"
    r"(?:wherever|where\s+ever)\s+(?:in\s+the\s+world\s+)?(?:you|we)\s+(?:want|like|choose|live|are|'re|please)|"
    r"(?:location|where\s+you\s+(?:live|are)|time\s*-?zones?)\s+(?:really\s+)?(?:doesn't|does\s+not|don't|do\s+not|is\s+not|isn't|are\s+not|aren't)\s+"
    r"(?:really\s+)?(?:matter|an\s+issue|important|a\s+problem|a\s+concern)|"
    r"(?:you|work\w*|live|be\s+based|hire|hiring|engineers|developers|candidates|remote\w*|fans|anyone|people)\s+(?:\w+\s+){0,4}"
    r"(?:from\s+)?any\s?where\s+(?:in|on)\s+the\s+(?:world|planet|globe)|open\s+to\s+anyone\s+from\s+anywhere|"
    r"no\s+(?:nationality|geographic\w*|country|location)\s+(?:boundaries|restrictions?|limits?)|"
    r"(?:all|any)\s+(?:geographies|time\s*-?zones?|timezones?)\s+(?:are\s+)?(?:welcome|ok|fine)|from\s+any\s+time\s*-?zone|in\s+any\s+time\s*-?zone|"
    r"(?:candidates|applicants)\s+world[\s-]?wide|"
    r"(?:work|live|be\s+based)\s+(?:\w+\s+){0,2}in\s+any\s+part\s+of\s+the\s+world)"
)
WORLD_FIELD = _rx(r"(?:^|[,/;(]\s*)(?:the\s+)?(?:world|global|anywhere|worldwide|world\s?wide|planet\s+earth|earth|everywhere|international)"
                  r"(?=\s*(?:$|[,/;)]|\(|but\b))")

HIRE_ANYWHERE = _rx(
    r"(?:hire|hiring|recruit\w*|employ\w*|work\s+with\s+people)\s+(?:\w+\s+){0,4}"
    r"(?:anywhere|worldwide|globally|from\s+any\s+country|around\s+the\s+world|all\s+over\s+the\s+world|"
    r"in\s+any\s+(?:country|time\s*zone))"
)

NOT_A_JOB = _rx(r"^(?:\s*(?:sorry|hi all|hey|this thread|seeking work|looking for work|"
                r"interesting|i\s+(?:might|wish|think|see|notice))\b)")


# A time-zone *requirement* stated anywhere in the post ("4h overlap with US Eastern").
TZ_REQ = _rx(
    r"(?:\b(?:utc|gmt)\s*[+\-±]\s*\d|"
    r"overlap\w*\s+(?:\w+\s+){0,6}(?:time|hours?|tz|zones?|utc|gmt|est|pst|cet|et|pt|eastern|pacific|central|morning|afternoon|day)\b|"
    r"\b(?:" + NON_EMEA + r"|" + EMEA_COUNTRIES + r"|sydney|melbourne|tokyo|singapore|bangalore|pacific|eastern|central|us|eu)"
    r"\s+(?:time(?!s)|office\s+hours|working\s+hours|business\s+hours|afternoons?|mornings?|daytime)\b(?!\s+(?:to|for|off))|"
    r"(?:same|similar|nearby|compatible|close)\s+(?:\w+\s+)?(?:time\s*-?zones?|working\s+hours|hours)|time\s*-?zone\s+dependent|"
    r"\d\s*\+?\s*h(?:ou)?rs?\s+(?:of\s+)?overlap|within\s+(?:a\s+few|\d+)\s*(?:h|hours?)\s+(?:of|from)|"
    r"(?:\+\s*/?\s*-|±)\s*\d+\s*(?:h\b|hrs?\b|hours?)|\d+\s*(?:h|hours?)\s+(?:time\s+)?difference|"
    r"(?:within|between|compatible\s+with)\s+(?:\w+\s+){0,3}time\s*-?zones?|time\s*-?zones?\s+(?:between|from|within|of|in|compatible)|"
    r"(?:us|eu|european|american|americas|emea|eastern|pacific|central|mountain|east\s+coast|west\s+coast)\s+(?:time\s*-?zones?|working\s+hours|business\s+hours)|"
    r"\d\s*(?:am|pm|:\d\d)\s*(?:-|to)\s*\d+\s*(?:am|pm|:\d\d)?\s*(?:est|edt|pst|pdt|cet|cest|et|pt|ct|utc|gmt|eastern|pacific)\b)"
)

STOP_RIGHT = _rx(r"\s(?:or|and\s+(?:on-?site|in[- ]office|office|in\s+person))\s|\||;|\bon-?site\b|\bin[- ]office\b|\bhybrid\b|"
                 r"\bbut\s+(?:we|our|you)\b|\bvisa\b")
LEFT_WORDS = re.compile(r"((?:[A-Za-z.]+[ \-]){1,3})$")
LEFT_STOP = _rx(r"\b(?:or|and|to|in|from|at)\b|[/,]")
SOFT_PIECE = _rx(r"prefer\w*|ideally|priorit\w*|works\s+best|try\s+to|negotiable|"
                 r"bonus|a\s+plus|nice\s+to\s+have|strongly\s+prefer|"
                 r"\bprefer\b|but\s+not\s+required|if\s+possible|exceptional")


def _strip_soft(text):
    """Drop list pieces that only state a preference ("Florida preferred")."""
    pieces = re.split(r"[,;()]|\s(?:or|but)\s", text)
    kept = [p for p in pieces if not SOFT_PIECE.search(p)]
    return " , ".join(kept)


def _qualifier(clause, start, end):
    """Text that qualifies the remote mention at clause[start:end]."""
    right = clause[end:]
    m = re.match(r"\s*[:\-,]?\s*(?:ok|okay|only|possible|friendly|welcome|available|work)?\s*\(", right, re.I)
    if m:
        depth, i = 1, m.end()
        while i < len(right) and depth:
            depth += {"(": 1, ")": -1}.get(right[i], 0)
            i += 1
        q_right = right[:i]
        # "Remote (Europe) only" -- keep one trailing word.
        q_right += re.match(r"\s*\w*", right[i:]).group(0)
    else:
        stop = STOP_RIGHT.search(right)
        q_right = right[: stop.start()] if stop else right
        q_right = q_right[:120]
    before = clause[:start]
    lw = LEFT_WORDS.search(before)
    q_left = ""
    if lw:
        words = lw.group(1)
        # Only words glued to "remote": "US remote", "EU-based remote", "Remote: US".
        parts = re.split(LEFT_STOP, words)
        q_left = parts[-1] if parts else ""
    return q_left, q_right


DESCRIPTIVE = _rx(r"(?:team|teams|employees|engineers|colleagues|people|staff|offices?|customers|clients|users|we|we're|we\s+are|our|"
                  r"spread|scattered|spans?|spanning|distributed|located|based|across|members|folks|company|in\s+\d+|several|multiple|many|"
                  r"applications|used)\W+(?:\w+\W+){0,4}$")


def _drop_descriptions(text):
    """Remove "our team is spread around the world"-style phrases: they describe, not limit."""
    def repl(m):
        return " " if DESCRIPTIVE.search(text[max(0, m.start() - 50): m.start()]) else m.group(0)
    text = re.sub(r"(?:(?:all\s+)?(?:around|across|over|all\s+over)\s+the\s+(?:world|globe)|worldwide|globally|"
                  r"(?:\w+[-/]\w+|several|multiple|many|\d+|two|three|four|five|six)\s+time\s*-?zones?)", repl, text, flags=re.I)
    return text


def _place_label(text):
    """Label for the places/time zones named in a piece of text, or None if none."""
    text = _drop_descriptions(_strip_soft(text))
    w = WORLD.search(text)
    if w and not (w.group(0).lower().startswith("anywhere") and
                  (NON_EMEA_PLACE.search(text[max(0, w.start() - 20):w.start()]) or
                   NON_EMEA_CS.search(text[max(0, w.start() - 20):w.start()]))):
        return "WORLDWIDE", w.group(0)
    masked = PLACE_AS_TZ.sub(" TZ_LIMIT ", TZ_OFFSET.sub(" TZ_LIMIT ", text))
    m = EMEA_REGION.search(masked) or EMEA_REGION_CS.search(masked)
    if m:
        return "EMEA", m.group(0)
    m = EMEA_COUNTRY.search(masked)
    if m:
        return "COUNTRY_EMEA", m.group(0)
    m = NON_EMEA_PLACE.search(masked) or NON_EMEA_CS.search(masked)
    if m:
        return "NO", m.group(0)
    if "TZ_LIMIT" in masked or TZ.search(text):
        m = TZ_OFFSET.search(text) or PLACE_AS_TZ.search(text) or TZ.search(text)
        return "TZ", m.group(0).strip()
    return None


# A header field that is nothing but places, e.g. "Canada, US" or "EU time zones".
PLACE_FIELD_FILLER = _rx(r"\b(?:only|remote(?:ly)?|based|preferred|and|or|within|in|the|time\s*-?zones?|tz|hours|"
                         r"full[- ]?time|part[- ]?time|contract)\b|[\s,/&()+\-:.]")


def _country_field(field):
    """If a header field lists only countries/regions/time zones, its label; else None."""
    if len(field) > 60 or REMOTE_WORD.search(field):
        return None
    rest = field
    for rx in (WORLD, EMEA_REGION, EMEA_REGION_CS, NON_EMEA_CS, TZ):
        rest = rx.sub(" ", rest)
    # Country/region names only -- cities make it an office list, not a limit.
    rest = re.sub(r"\b(?:u\.?s\.?a?\.?|usa|united\s+states|america(?:n|s)?|north\s+america|canada|mexico|brazil|"
                  r"latam|latin\s+america|south\s+america|india|apac|asia|australia|new\s+zealand|"
                  + EMEA_COUNTRIES.split("|berlin")[0] + r")\b", " ", rest, flags=re.I)
    rest = PLACE_FIELD_FILLER.sub("", rest)
    if rest:
        return None
    return _place_label(field)


def _lines(text):
    return [l.strip() for l in text.split("\n") if l.strip()]


def _clauses(text):
    """Yield (clause, is_listy, line_index). Header/list lines split on '|', prose on sentences."""
    for li, line in enumerate(_lines(text)):
        listy = li == 0 or len(line) < 160 or line.count("|") >= 2
        parts = re.split(r"\s*\|\s*|\s*;\s*", line) if "|" in line or listy else [line]
        for part in parts:
            pieces = _split_sentences(part) if len(part) > 160 else [part]
            for p in pieces:
                if p.strip():
                    yield p.strip(), listy, li


def _split_sentences(line):
    """Split on sentence ends, never inside parentheses or after "U.S."."""
    parts, depth, cur = [], 0, []
    for i, ch in enumerate(line):
        cur.append(ch)
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and ch in ".!?" and (i + 1 == len(line) or line[i + 1] == " "):
            tail = "".join(cur[-5:]).lower()
            if not re.search(r"(?:\bu\.s|\be\.g|\bi\.e|\betc|\bvs|\bu\.k|\bst|\bmr|\bdr|\binc|\bjr|\bsr)\.$", tail):
                parts.append("".join(cur))
                cur = []
    if cur:
        parts.append("".join(cur))
    return parts


def _is_job_mention(clause, m, listy):
    word = m.group(0).lower()
    before, after = clause[: m.start()], clause[m.end():]
    if word in ("anywhere", "worldwide") and re.match(
            r"\s*(?:offices?|locations?|presence|customers|users|clients|subscribers|operators|sites|teams?\b|brands?|markets?|regulation|"
            r"via|with\s+(?:a|an|our|the)|on\s+(?:any|your))", after, re.I):
        return False
    if word.startswith("remote") and NOT_JOB_AFTER.match(after):
        return False
    if word in ("anywhere", "worldwide"):
        if WORLD_NOT_JOB.search(before[-60:]) and not re.search(r"remote|work|hire|hiring|live|based", before[-60:], re.I):
            return False
        if len(clause) > 45 and not re.search(
            r"remote|work(?:ing)?\s+from|\bhire|hiring|\blive\b|based\s+anywhere|located|candidates|applicants|employees|work\s+anywhere|location:",
            clause, re.I,
        ):
            return False
    if not listy and not OFFER.search(clause):
        return False
    return True


def _mention_label(clause, m):
    near = clause[max(0, m.start() - 40): m.end() + 60]
    neg = NEGATED.search(near)
    if neg:
        return "NO", neg.group(0), True
    part = PARTIAL.search(near)
    if part and not re.search(r"\bor\s+(?:fully\s+)?remote|\bfully\s+remote|100%\s+remote|remote\s*(?:or|/)\s*(?!hybrid)|"
                              r"(?:hybrid|on-?site)\s*(?:or|/)\s*remote", near, re.I):
        return "NO", part.group(0), True
    q_left, q_right = _qualifier(clause, m.start(), m.end())
    lab = _place_label(q_left + " " + m.group(0) + " " + q_right)
    if lab is None and len(clause) < 80:
        region = (WORLD_FIELD.search(clause) or EMEA_REGION.search(clause) or EMEA_REGION_CS.search(clause))
        if region and not DESCRIPTIVE.search(clause[: region.start()]):
            lab = ("WORLDWIDE" if WORLD_FIELD.search(clause) else "EMEA", region.group(0).strip(" ,/;("))
    if lab is None:
        return "UNSPECIFIED", m.group(0), False
    return lab[0], lab[1], True


def classify(raw_html):
    """Return (label, evidence) for one top-level comment."""
    text = clean(raw_html)
    if not text.strip():
        return "NO", "empty"
    first = _lines(text)[0]
    if NOT_A_JOB.match(text) and "|" not in first:
        return "NO", "not a job post"

    qualified, unqualified = [], []
    line_places = {}
    for li, line in enumerate(_lines(text)):
        if li and "|" in line and len(line) < 200:
            places = []
            for f in re.split(r"\s*\|\s*", line):
                for cand in [f] + re.findall(r"\(([^()]{2,40})\)", f):
                    lab = _country_field(cand)
                    if lab:
                        places.append(lab)
            if places:
                line_places[li] = places
    header_fields = [f.strip() for f in re.split(r"\s*\|\s*", first)] if "|" in first else []
    candidates = []
    for i, f in enumerate(header_fields):
        if i:
            candidates.append(f)
        candidates += re.findall(r"\(([^()]{2,40})\)", f)
    field_places = [lab for lab in (_country_field(f) for f in candidates) if lab]
    field_places += [lab for lab in (_place_label(f) for f in header_fields[1:]
                                     if len(f) < 60 and (EMEA_REGION.search(f) or EMEA_REGION_CS.search(f))
                                     and not REMOTE_WORD.search(f)) if lab and lab[0] == "EMEA"]
    world_field = next((f for f in header_fields[1:] if WORLD_FIELD.search(f)), None)
    if world_field:
        field_places = [("WORLDWIDE", world_field)]

    for clause, listy, li in _clauses(text):
        for m in REMOTE_WORD.finditer(clause):
            if not _is_job_mention(clause, m, listy):
                continue
            label, ev, is_qualified = _mention_label(clause, m)
            if is_qualified:
                qualified.append((label, ev, clause))
            elif li in line_places:
                qualified.extend((l, e, clause) for l, e in line_places[li])
            elif li == 0 and field_places:
                # "Acme | Canada, US | Remote": the place field limits the remote field.
                qualified.extend((l, e, clause) for l, e in field_places)
            else:
                unqualified.append((label, ev, listy, clause))

    onsite_only = bool(re.search(r"\bon-?site\b|\bin[- ]office\b|\bin\s+person\b", first, re.I)) and not HEADER_REMOTE_OK.search(first)
    if onsite_only:
        qualified = [q for q in qualified if q[2] in _header_clauses(first)]
        unqualified = []
    if not qualified and not unqualified:
        if onsite_only:
            return "NO", "on-site"
        wp = WORLD_PROSE.search(text)
        if wp and not _relocation(text, wp):
            return "WORLDWIDE", wp.group(0)
        return "NO", "no remote mention"

    # Unqualified prose ("we're remote-first") repeats a qualified mention;
    # unqualified list lines ("Product Engineer (remote)") may be another role.
    pool = list(qualified)
    if not qualified:
        pool += [(l, e, c) for l, e, _, c in unqualified]
    else:
        pool += [(l, e, c) for l, e, listy, c in unqualified if listy and not _all_no(qualified)]
    # "Remote, anywhere BUT must be authorized to work in the US" -- the limit wins.
    pool = [("NO", (HARD_US.search(c) or HARD_US_CS.search(c)).group(0), c)
            if (HARD_US.search(c) or HARD_US_CS.search(c)) and not SOFT_PIECE.search(c) and l != "EMEA" else (l, e, c)
            for l, e, c in pool]
    label, ev, _ = max(pool, key=lambda x: RANK[x[0]])

    hard = HARD_US.search(text) or HARD_US_CS.search(text)
    if hard and SOFT_PIECE.search(text[max(0, hard.start() - 40): hard.end() + 40]):
        hard = None
    anywhere = HIRE_ANYWHERE.search(text) or WORLD_PROSE.search(text)
    if anywhere and (_relocation(text, anywhere) or onsite_only):
        anywhere = None
    if anywhere and not hard and RANK[label] >= RANK["UNSPECIFIED"] and RANK[label] < RANK["WORLDWIDE"]:
        label, ev = "WORLDWIDE", anywhere.group(0)
    if hard and label not in ("NO", "EMEA") and not _multi_role(text):
        return "NO", hard.group(0)
    if label == "UNSPECIFIED":
        for tz in TZ_REQ.finditer(text):
            if not SOFT_PIECE.search(text[max(0, tz.start() - 60): tz.end() + 40]):
                return "TZ", tz.group(0)
    return label, ev


def _multi_role(text):
    """Posts listing roles with their own locations; a limit on one isn't a limit on all."""
    lines = _lines(text)
    with_place = [l for l in lines[1:] if len(l) < 200 and REMOTE_WORD.search(l) and (
        WORLD.search(l) or EMEA_REGION.search(l) or EMEA_REGION_CS.search(l) or NON_EMEA_PLACE.search(l) or NON_EMEA_CS.search(l))]
    return len(with_place) >= 2


def _header_clauses(first):
    return {c for c, _, li in _clauses(first) if li == 0}


def _relocation(text, m):
    """"Hiring from anywhere" that is about relocating people to an office."""
    near = text[max(0, m.start() - 150): m.end() + 150]
    return bool(re.search(r"relocat|visa|sponsor|move\s+to|moving\s+to", near, re.I))


def _all_no(qualified):
    return all(q[0] == "NO" for q in qualified)


OFFER = _rx(
    r"(?:remote\s+(?:ok|okay|friendly|possible|available|welcome|considered|option|position|role|job|"
    r"work(?:er)?s?\s+(?:welcome|ok|possible|is)|employee|candidates?|applicants?|engineers?|developers?|hires?|"
    r"first|only|opportunit|team\b|company|org|culture|setup|policy|basis|contract|from|within|in\b|across|anywhere)|"
    r"(?:fully|100%|completely|entirely|totally|all|full[- ]time|full|primarily|mostly)[\s-]+remote|"
    r"(?:work|working|hire|hiring|join\w*|be|is|are)\s+(?:\w+\s+){0,3}remote(?:ly)?|"
    r"(?:or|and|/|,)\s*remote|remote\s*(?:or|/|,|\(|:|-)|"
    r"(?:open|happy|willing)\s+to\s+(?:\w+\s+){0,2}remote|remote\s+is\s+(?:fine|ok|possible|an\s+option)|"
    r"location\s*:|work\s+from\s+(?:home|anywhere)|(?:remote|work|hire|hiring|live|based)\W+(?:\w+\W+){0,3}(?:anywhere|worldwide)|"
    r"distributed\s+team|telecommut)"
)
