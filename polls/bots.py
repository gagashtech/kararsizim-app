"""
Sayfa boş kalmasın diye örnek anket, oy ve yorum üreten bot hesapları.

Botlar arayüzde "bot" etiketiyle gösterilir ve gerçek üyelerin anketlerine dokunmaz.
BOTS_ENABLED kapalıyken hiçbir şey yapmaz.
"""

import random
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone

from accounts.models import User

from .models import Comment, Option, Poll, Vote, open_filter

TARGET_OPEN_POLLS = 4
KEEP_FOR = timedelta(days=2)

BOT_NAMES = [
    "cayci_dayi", "simitci_ece", "uykucu_mert", "zeynep_krr", "kahve_molasi",
    "burak34", "denizli_elif", "gececi_can", "mahalle_abla", "tostcu_kaan",
]

# (soru, seçenekler, yorumlar, son geçerlilik tarihi veya None)
TOPICS = [
    ("Akşam yemeğine ne yapsam?", ["Menemen", "Makarna", "Dışarıdan söyle"],
     ["Menemen her zaman kurtarır.", "Soğanlı mı soğansız mı, asıl kavga orada."], None),
    ("Çay mı, Türk kahvesi mi?", ["Çay", "Türk kahvesi"],
     ["Günün bu saatinde çay derim.", "Yanında lokum varsa kahve."], None),
    ("Hafta sonu ne yapılır?", ["Sahilde yürüyüş", "Evde dizi", "Arkadaşlarla buluşma"],
     ["Hava güzelse sahil, değilse battaniye."], None),
    ("Kış tatili için nereye gidilir?", ["Kapadokya", "Uludağ", "Antalya", "Evde otur"],
     ["Kapadokya kışın ayrı güzel oluyor.", "Bütçe deyince evde otur kazanıyor."], None),
    ("Mantı yoğurtlu mu, sade mi?", ["Bol sarımsaklı yoğurt", "Sade"],
     ["Sarımsaksız mantı olmaz.", "Yarın iş varsa sarımsağı az koyun :)"], None),
    ("Bu akşam film mi, dizi mi?", ["Film", "Dizi"],
     ["Dizi diyen sabaha kadar oturuyor, söylemedi demeyin."], None),
    ("Yapay zekâyı en çok ne için kullanıyorsun?", ["Ders ya da iş", "Yazı ve çeviri", "Sohbet", "Kullanmıyorum"],
     ["Ödevde fikir almak için birebir.", "Ben hâlâ kendim uğraşmayı seviyorum."], None),
    ("Telefonu yatmadan önce bırakabiliyor musun?", ["Evet", "Deniyorum", "Mümkün değil"],
     ["Beş dakika diye başlayıp bir saat oluyor."], None),
    ("Spora sabah mı gidilir, akşam mı?", ["Sabah", "Akşam", "Spor mu?"],
     ["Sabah giden insanlara saygım sonsuz."], None),
    ("Kahvaltının yıldızı hangisi?", ["Sucuklu yumurta", "Simit peynir", "Börek"],
     ["Pazar günüyse sucuklu yumurta.", "Sıcak simidin yerini tutmaz."], None),
    ("Yağmurlu havada en iyisi ne?", ["Kitap", "Uyku", "Mercimek çorbası"],
     ["Çorba içip uyumak da bir seçenek olmalıydı."], None),
    ("Arkadaşa hediye: ne alınır?", ["Kitap", "Kupa", "Birlikte yemek"],
     ["Birlikte yemek, hem hatıra kalıyor."], None),
    ("Online mı alışveriş, mağazadan mı?", ["İnternetten", "Mağazadan"],
     ["Ayakkabıyı denemeden alamıyorum."], None),
    ("Dondurma kışın yenir mi?", ["Tabii ki", "Asla"],
     ["Kışın dondurma ayrı keyif, annem duymasın."], None),
    ("Yılbaşı gecesi ne yapıyorsun?", ["Aileyle evde", "Arkadaşlarla", "Dışarıda", "Erken uyurum"],
     ["Tombala olmadan yılbaşı olmaz.", "On ikiyi göremeyenler burada mı?"], date(2026, 12, 31)),
    ("Yılbaşı sofrasında olmazsa olmaz?", ["Hindi", "Mezeler", "Kestane", "Meyve tabağı"],
     ["Kestane kokusu yeter."], date(2026, 12, 31)),
]


def bot_users():
    """Bot hesaplarını döner; gerçek bir üyenin aldığı ada dokunmaz."""
    existing = dict(User.objects.filter(username__in=BOT_NAMES).values_list("username", "is_bot"))
    User.objects.bulk_create(
        [
            # .invalid alan adı gerçek bir adres olamaz; parola kullanılamaz, giriş yapılamaz.
            User(username=name, email=f"{name}@bot.invalid", password=make_password(None), is_bot=True)
            for name in BOT_NAMES
            if name not in existing
        ],
        ignore_conflicts=True,
    )
    return list(User.objects.filter(username__in=BOT_NAMES, is_bot=True))


def create_bot_poll(topic, bots):
    question, texts, comments, _ = topic
    owner = random.choice(bots)
    poll = Poll.objects.create(owner=owner, question=question, duration_minutes=random.choice([60, 1440]))
    # auto_now_add yüzünden tarih sonradan geriye alınır.
    age = timedelta(minutes=random.randint(2, 40))
    Poll.objects.filter(pk=poll.pk).update(created_at=timezone.now() - age)
    options = Option.objects.bulk_create(
        Option(poll=poll, text=text, position=position) for position, text in enumerate(texts, start=1)
    )
    others = [bot for bot in bots if bot != owner]
    Vote.objects.bulk_create(
        Vote(poll=poll, option=random.choice(options), user=voter)
        for voter in random.sample(others, min(len(others), random.randint(2, 6)))
    )
    for author, text in zip(random.sample(others, min(len(others), len(comments))), comments):
        comment = Comment.objects.create(poll=poll, user=author, text=text)
        Comment.objects.filter(pk=comment.pk).update(created_at=timezone.now() - age * random.random())


def delete_old_bot_polls():
    """Kapanmış ve gerçek kimsenin katılmadığı eski bot anketlerini temizler."""
    (
        Poll.objects.filter(owner__is_bot=True, created_at__lt=timezone.now() - KEEP_FOR)
        .exclude(votes__user__is_bot=False)
        .exclude(votes__guest_token__isnull=False)
        .exclude(comments__user__is_bot=False)
        .delete()
    )


def ensure_activity():
    """Açık bot anketi azaldıysa yenilerini ekler."""
    if not settings.BOTS_ENABLED:
        return
    open_questions = list(Poll.objects.filter(open_filter(), owner__is_bot=True).values_list("question", flat=True))
    missing = TARGET_OPEN_POLLS - len(open_questions)
    if missing <= 0:
        return
    today = timezone.localdate()
    topics = [t for t in TOPICS if t[0] not in open_questions and (t[3] is None or today <= t[3])]
    with transaction.atomic():
        bots = bot_users()
        if len(bots) < 2:
            return
        delete_old_bot_polls()
        for topic in random.sample(topics, min(missing, len(topics))):
            create_bot_poll(topic, bots)
