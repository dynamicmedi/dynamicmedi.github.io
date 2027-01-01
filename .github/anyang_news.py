"""안양 정관장 레드부스터스 기사 제목 모으기 (개인용).
언론사가 공개한 RSS만 읽고, 제목·매체·시각·링크만 저장한다. 본문과 사진은 저장하지 않는다.
사용: python anyang_news.py <이전 news.json 또는 없음> <출력 경로>"""
import datetime as dt, html, json, re, sys, urllib.parse, urllib.request, urllib.robotparser
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

FEEDS = [  # 이름, 주소, 농구 전문 여부
    ('점프볼', 'https://jumpball.co.kr/news/rss.php', True),
    ('바스켓코리아', 'https://basketkorea.com/news/rss.php', True),
    ('루키', 'https://www.rookie.co.kr/rss/allArticle.xml', True),
    ('뉴시스', 'https://www.newsis.com/RSS/sports.xml', False),
]
UA = 'anyang-seat-news/1.0 (personal; +https://dynamicmedi.github.io/anyang-seat/)'
KST = dt.timezone(dt.timedelta(hours=9))
TEAM = re.compile('정관장|레드부스터스')
OTHER = re.compile('배구|V-?리그|V-?League|레드스파크스|바둑|탁구|배드민턴', re.I)
HOOP = re.compile('농구|KBL|쿼터|3점슛|리바운드|레드부스터스', re.I)
RIVAL = re.compile('삼성|SK|LG|KT|KCC|DB|소노|가스공사|모비스')
KEEP_DAYS, KEEP = 21, 30


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=25).read(3_000_000)


def allowed(url):
    p = urllib.parse.urlsplit(url)
    try:
        txt = get(f'{p.scheme}://{p.netloc}/robots.txt').decode('utf-8', 'replace')
    except Exception:
        return True
    r = urllib.robotparser.RobotFileParser()
    r.parse(txt.splitlines())
    return r.can_fetch(UA, url)


def when(s):
    s = (s or '').strip()
    for f in (parsedate_to_datetime, dt.datetime.fromisoformat):
        try:
            d = f(s)
            return (d if d.tzinfo else d.replace(tzinfo=KST)).astimezone(KST)
        except Exception:
            pass


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(s or '')))).strip()


def relevant(title, body, hoop_only):
    """제목에 팀 이름이 있거나, 본문 앞부분이 이 팀 이야기인 농구 기사만"""
    if OTHER.search(title) or (not hoop_only and OTHER.search(body)):
        return False
    lead = body[:400]
    if TEAM.search(title):
        return hoop_only or bool(HOOP.search(title + ' ' + lead))
    return hoop_only and not RIVAL.search(title) and len(TEAM.findall(lead)) >= 2


def parse(name, raw, hoop_only):
    out = []
    for it in ET.fromstring(raw).iter('item'):
        v = {c.tag.split('}')[-1]: (c.text or '') for c in it}
        t, link, d = clean(v.get('title')), (v.get('link') or '').strip(), when(v.get('pubDate') or v.get('date'))
        if t and d and re.match(r'https?://', link) and relevant(t, clean(v.get('description')), hoop_only):
            out.append({'t': t[:140], 's': name, 'd': d.isoformat(timespec='minutes'), 'u': re.sub('^http:', 'https:', link)})
    return out


def main(prev, dest):
    try:
        old = json.load(open(prev, encoding='utf-8'))
    except Exception:
        old = {}
    now, items, ok = dt.datetime.now(KST), list(old.get('items', [])), []
    for name, url, hoop in FEEDS:
        try:
            if not allowed(url):
                print(name, 'robots.txt 에서 허용하지 않아 건너뜀')
                continue
            got = parse(name, get(url), hoop)
            ok.append(name)
            items += got
            print(name, len(got), '건')
        except Exception as e:
            print(name, '실패:', type(e).__name__, e)
    if not ok:
        sys.exit('모든 RSS를 읽지 못함')
    seen, res = set(), []
    for x in sorted(items, key=lambda x: x['d'], reverse=True):
        k = re.sub(r'\W', '', x['t'])
        at = dt.datetime.fromisoformat(x['d'])
        if not TEAM.search(x['t']) and RIVAL.search(x['t']):
            continue  # 제목이 다른 팀 이야기
        if k in seen or x['u'] in seen or not (now - dt.timedelta(days=KEEP_DAYS) < at < now + dt.timedelta(hours=1)):
            continue
        seen |= {k, x['u']}
        res.append(x)
    json.dump({'checked': now.isoformat(timespec='minutes'), 'sources': ok, 'items': res[:KEEP]}, open(dest, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('저장', len(res[:KEEP]), '건')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
