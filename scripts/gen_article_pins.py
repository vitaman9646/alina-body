#!/usr/bin/env python3
"""Generate pin images for articles that don't have one yet (RSS/Pinterest/Дзен).

Reads posts from Supabase, HEAD-checks each article's deterministic pin URL
(https://…/pinterest/pin-<slug>.jpg) for idempotency, and for any missing pin
picks a topic-matched source image, builds a 2:3 pin via gen_pins.build_pin,
and uploads to Supabase alina-media/pinterest/pin-<slug>.jpg.

MUST run under a python with Pillow + requests — cron uses .venv-tts/bin/python
(NOT /usr/bin/python3, which lacks Pillow).

Usage: python3 scripts/gen_article_pins.py [--dry-run] [--limit N]
"""
import io
import os
import re
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_pins import build_pin, resolve_source, load_creds, PUBLIC_BASE  # noqa: E402

PIN_BASE = PUBLIC_BASE + "/pinterest"
FLAT_PLATE = "/home/hermes/alina-body/alina-media/illustrations/flat/овощи-тарелка-белки-углеводы.jpg"

# topic keyword (regex, matched against lowercased title) -> source image
SOURCES = [
    # поездка/отпуск/отель — короткая сессия «после занятия» дома/в номере (девушка на
    # коврике с полотенцем и бутылкой воды), а не общий casual (чай с булкой в кафе)
    (r"поездк|отпуск|в номере|отел[еья]|командировк|чемодан", "char/post-workout.jpg"),
    # утренняя зарядка — про лёгкую разминку/потягивание утром (девушка в спортивной
    # форме тянется руками вверх у окна), а не про общий casual с чаем в кафе
    (r"утренн.{0,3}зарядк|зарядк", "char/stretch.jpg"),
    # баня/сауна после тренировки — про спокойное «после занятия» с полотенцем и водой,
    # а не общий casual (чай с булкой в кафе читается как «уют вместо тренировки»)
    (r"баня|баню|бане|саун|веник|хамам|парная|парную|парной", "char/post-workout.jpg"),
    # локоть в отжиманиях/планке: «планк» в заголовке иначе уводит в правило
    # «пресс|живот|планк» → char/plank.jpg (планка на предплечьях — ровно провокатор,
    # а не спокойный «после занятия»). Берём post-workout: сидит на коврике с полотенцем.
    (r"локоть|локт|эпикондилит|теннисный локоть|локоть гольфиста", "char/post-workout.jpg"),
    # витамин D зимой — спокойный домашний разбор добавки (как креатин/коллаген),
    # а не «уют против тренировки» из casual и не зимняя мотивация
    (r"витамин ?d|витамин ?д|25\(oh\)d|холекальциферол", "char/post-workout.jpg"),
    # новогодние праздники / переедание за столом — спокойный домашний портрет без вины
    # (casual читается как «уют вместо тренировки»: чай и булка в кафе)
    (r"новогодн|новый год|праздник|празднич|каникул|застоль", "char/portrait-smile.jpg"),
    # диастаз прямых мышц живота — спокойный домашний разбор и бережная подача,
    # а не планка (иначе «живот» в заголовке уводит в правило «пресс|живот|планк» → plank)
    (r"диастаз|белая линия|межпрям", "char/post-workout.jpg"),
    # голень после прыжков / шинсплинт — про ударную нагрузку и бег по дорожке,
    # а не про планку (иначе «прыжк» в заголовке уводит в правило «кардио|прыжк» → side-plank)
    (r"голень|голени|шинсплинт|шин-сплинт", "char/outdoor.jpg"),
    # коллаген — про спокойный домашний разбор добавки без хайпа, а не про растяжку
    # (слово «сустав» в заголовке иначе уводит в правило «разминк|сустав» → stretch)
    (r"коллаген", "char/post-workout.jpg"),
    # алкоголь и тренировки — тема 18+ без морали и без «бокала в кадре»:
    # спокойный домашний портрет (portrait-smile), а не общий casual с чаем в кафе
    (r"алкогол|похмель|бокал вина|пятничный вечер", "char/portrait-smile.jpg"),
    # грудь и спортивный бюстгальтер — про спортивный топ и спокойную уверенную подачу;
    # иначе слово «прыжки» в заголовке уводит в правило «кардио|прыжк» → side-plank
    (r"бюстгальтер|грудь на тренировке|провис|грудь.*прыжк", "char/sportswear.jpg"),
    # «колет в боку» на кардио — про движение/бег, а не общий «casual» с чаем
    (r"колет в боку|боль в боку|в боку на тренировке", "char/outdoor.jpg"),
    # аппетит и голод после тренировки — про «после занятия», а не про тарелку с едой
    # (иначе попадает в пищевое правило через «есть»/«еда» или падает в общий casual с чаем)
    (r"хочется есть|аппетит|переедан|заслужила|наеда|волчий голод", "char/post-workout.jpg"),
    # кожа и высыпания после тренировки — про спокойное «после занятия» (душ, полотенце),
    # а не про общий «casual» с чаем в кафе
    (r"прыщ|акне|высыпан|сыпь|фолликулит|потниц", "char/post-workout.jpg"),
    # зимняя мотивация / «не хочется тренироваться» — про домашнюю спокойную подачу без вины,
    # а не про кафе с чаем (casual читается как «уют вместо тренировки»)
    (r"зимой не хочется|зимн|хандра|сезонн|не хочется тренироваться", "char/portrait-smile.jpg"),
    # метаболизм / «после 25» — про движение в течение дня и прогулки, а не про кафе (casual)
    (r"метаболизм|обмен веществ", "char/outdoor.jpg"),
    # низкий ферритин / дефицит железа — про усталость и отдых дома, а не общий «casual»
    (r"ферритин|железодефиц|дефицит железа|анеми", "char/post-workout.jpg"),
    # сидячий день / перерывы на движение — про «встать и пройтись», а не про вечер/сон (иначе ловит правило «вечер»)
    (r"сидяч|сиден|сижу|просидет|за столом", "char/outdoor.jpg"),
    # страх перекачаться / гипертрофия — про уверенную подачу без бодибилдинга, а не про «мышцы болят»
    (r"перекачат|накачат|раскачат|гипертроф|мышечная масса", "char/confident.jpg"),
    # плохо на тренировке (тошнота, потемнение в глазах, головокружение) — про «сесть и отдышаться», не про общий casual
    (r"тошнит|тошнот|темнеет в глазах|кружится голова|головокруж|плохо на тренировке", "char/post-workout.jpg"),
    # креатин / добавки — про спокойный домашний разбор без хайпа о «чудо-порошке»
    (r"креатин|добавк|спортпит|протеин", "char/post-workout.jpg"),
    # разгрузочная неделя / делоад — про отдых как часть программы, а не общий «casual»
    (r"разгрузочн|делоад|отдых от тренировок", "char/post-workout.jpg"),
    # судороги / сводит ноги — про растяжку и уставшую мышцу, а не про выпад в парке
    (r"сводит|судорог|спазм", "char/stretch.jpg"),
    # впадины на бёдрах / hip dips — про анатомию и ягодичные, не про общий «casual»
    (r"впадин|hip dip|ямк", "char/squat.jpg"),
    # отёки ног / лимфодренаж — про вечернюю усталость и лёгкость дома, а не про выпад в парке
    (r"отек|отёк|лимфодренаж|тяжесть в ногах|венозн", "char/post-workout.jpg"),
    # смена программы — про план и прогресс, а не про тарелку и не про конкретное движение
    (r"программ|менять упражнени|мышечная путаниц|периодизац", "char/confident.jpg"),
    # длительность занятия — про «короткая сессия и готово», не про тарелку и не про общий план
    (r"длиться|длительност|порог входа", "char/post-workout.jpg"),
    (r"простуд|болезн|температур|иммунитет|выздоровлен", "char/portrait-smile.jpg"),
    (r"вес(а|ы)? стоит|вес не уходит|весы|состав тела|плато", "char/confident.jpg"),
    (r"ягодиц|поп(а|ы|у)|glute", "char/squat.jpg"),
    (r"пресс|живот|планк", "char/plank.jpg"),
    (r"растяжк|гибкост|шпагат|мобильност", "char/stretch.jpg"),
    (r"валик|мфр|миофасц|массажн", "char/stretch.jpg"),
    (r"разминк|сустав|заминк", "char/stretch.jpg"),
    (r"рук(и|ами)|трицепс|бицепс", "char/resistance-band.jpg"),
    (r"резинк|эспандер|петл", "char/resistance-band.jpg"),
    (r"спин(а|ы|е)|поясниц|осанк|холка|сутул", "char/confident.jpg"),
    (r"кардио|прыжк|пульс|бег|интервал", "char/side-plank.jpg"),
    (r"пилатес|йог", "char/stretch.jpg"),
    (r"дыхан|дышать|вальсальв", "char/stretch.jpg"),
    (r"стоп|свод|плоскостоп|голеностоп", "char/lunge.jpg"),
    (r"ног(и|ами)|ляшк|бедр|присед|выпад", "char/lunge.jpg"),
    (r"цикл|месячн|женск", "char/casual.jpg"),
    (r"кортизол|стресс|перетрен|выгора", "char/portrait-smile.jpg"),
    (r"недосып|сон|вечер|перед сном|бессониц", "char/portrait-smile.jpg"),
    (r"шаг|ходьб|прогулк", "char/outdoor.jpg"),
    (r"вод(а|ы|у|ой)|пить|гидратац|обезвож", "char/post-workout.jpg"),
    # кофе и кофеин перед тренировкой — про чашку и подготовку, а не про тарелку с едой
    (r"кофе|кофеин|предтреник|энергетик", "char/post-workout.jpg"),
    # расход калорий на тренировке — про занятие и трекеры, не про тарелку
    (r"браслет|расход энерги|сжигает домашняя", "char/post-workout.jpg"),
    (r"белок|питани|еда|рацион|рецепт|продукт|кбжу|калори", f"local:{FLAT_PLATE}"),
    (r"окно|натощак|перекус|до и после тренировки|перед тренировкой", f"local:{FLAT_PLATE}"),
    (r"целлюлит", "char/lunge.jpg"),
    (r"бросить|мотивац|привычк|дисциплин|регулярн", "char/portrait-smile.jpg"),
    (r"сколько тренировок|тренировок в неделю|каждый день|частот", "char/confident.jpg"),
    (r"отдых|пауз|подход|перерыв", "char/post-workout.jpg"),
    (r"крепатур|мышц|боль|восстановлен", "char/post-workout.jpg"),
    (r"нач(ать|ат)|с нуля|нович", "char/sportswear.jpg"),
    (r"результат|срок|прогресс", "char/confident.jpg"),
]
DEFAULT = "char/casual.jpg"


def pick_source(title):
    t = (title or "").lower()
    for pat, src in SOURCES:
        if re.search(pat, t):
            return src
    return DEFAULT


def main():
    dry = "--dry-run" in sys.argv
    limit = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--limit=")), 0)

    url, key = load_creds()
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}

    r = requests.get(
        f"{url}/rest/v1/posts?select=slug,title&order=published_at.asc",
        headers=headers, timeout=30,
    )
    r.raise_for_status()
    posts = r.json()
    if limit:
        posts = posts[:limit]

    generated = skipped = failed = 0
    for p in posts:
        slug, title = p["slug"], p["title"]
        pin_url = f"{PIN_BASE}/pin-{slug}.jpg"
        try:
            if requests.head(pin_url, timeout=30, allow_redirects=True).status_code == 200:
                skipped += 1
                continue
        except requests.RequestException:
            pass

        src = pick_source(title)
        if dry:
            print(f"[dry] {slug[:48]}  <- {src}")
            generated += 1
            continue
        try:
            img, mode = resolve_source(src)
            out = build_pin(img, mode, title)
        except Exception as e:
            failed += 1
            print(f"SKIP {slug[:48]}: source failed: {e}")
            continue

        buf = io.BytesIO()
        out.save(buf, "JPEG", quality=88, optimize=True)
        up = requests.post(
            f"{url}/storage/v1/object/alina-media/pinterest/pin-{slug}.jpg",
            headers={
                "Authorization": f"Bearer {key}", "apikey": key,
                "x-upsert": "true", "Content-Type": "image/jpeg",
            },
            data=buf.getvalue(), timeout=120,
        )
        if up.status_code in (200, 201):
            generated += 1
            print(f"[+] {slug[:48]}  <- {src}")
        else:
            failed += 1
            print(f"[!] {slug[:48]} upload {up.status_code}: {up.text[:150]}")

    print(f"\nDone: {generated} generated, {skipped} already present, {failed} failed")


if __name__ == "__main__":
    main()
