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

TARGET_OPEN_POLLS = 8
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
    # Film ve dizi
    ("Yeşilçam gecesi: hangisi açılsın?", ["Hababam Sınıfı", "Tosun Paşa", "Süt Kardeşler", "Neşeli Günler"],
     ["Hababam Sınıfı'nı kaçıncı izleyişim bilmiyorum.", "Tosun Paşa replikleri ezberimde."], None),
    ("Cem Yılmaz filmlerinden hangisi?", ["G.O.R.A.", "A.R.O.G", "Hokkabaz"],
     ["Hokkabaz'ın hakkı yeniyor bence."], None),
    ("Baştan bir dizi açacaksın, hangisi?", ["Leyla ile Mecnun", "Behzat Ç.", "Ezel", "Avrupa Yakası"],
     ["Leyla ile Mecnun, tartışmaya kapalı.", "Avrupa Yakası yemek yerken çok iyi gidiyor."], None),
    ("Yabancı film: altyazı mı, dublaj mı?", ["Altyazı", "Dublaj"],
     ["Oyuncunun kendi sesini duymak isterim.", "Yemek yerken altyazı takip edilmiyor ama."], None),
    ("Harry Potter mı, Yüzüklerin Efendisi mi?", ["Harry Potter", "Yüzüklerin Efendisi", "İkisi de değil"],
     ["Hogwarts mektubumu hâlâ bekliyorum."], None),
    ("Marvel mı, DC mi?", ["Marvel", "DC", "Fark etmez"],
     ["Batman varsa DC derim.", "Marvel'ı takip etmek ders gibi oldu :)"], None),
    ("Hangi tür dizi seni ekrana bağlar?", ["Kore dizisi", "Türk dizisi", "Yabancı polisiye", "Anime"],
     ["Kore dizisine bir başladım, sabah oldu."], None),
    ("Kitap uyarlaması: önce hangisi?", ["Önce kitap", "Önce film", "Sadece film"],
     ["Kitabı okuyunca film hep eksik geliyor."], None),
    # Müzik ve medya
    ("Yolda ne dinlenir?", ["Türkçe pop", "Rap", "Rock", "Türkü"],
     ["Uzun yolda türkü başka oluyor.", "Kulaklık takılıysa rap."], None),
    ("Barış Manço mu, Cem Karaca mı?", ["Barış Manço", "Cem Karaca"],
     ["İkisinin de yeri ayrı ama sorulunca Manço.", "Cem Karaca'nın sesi bambaşka."], None),
    ("Düğünde pist ne zaman dolar?", ["90'lar pop", "Halay", "Roman havası", "Yeni şarkılar"],
     ["Halay başlayınca kimse oturamıyor."], None),
    ("Vakit en çok nerede gidiyor?", ["YouTube", "Instagram", "TikTok", "X"],
     ["YouTube'da tek video diye girip kayboluyorum."], None),
    ("Podcast mi, müzik mi?", ["Podcast", "Müzik"],
     ["Bulaşık yıkarken podcast iyi gidiyor."], None),
    ("Gündemi nereden öğreniyorsun?", ["Sosyal medya", "Haber siteleri", "Televizyon", "Arkadaşlardan"],
     ["Aile grubu benden önce duyuyor her şeyi."], None),
    # Oyun, teknoloji, gezi
    ("Oyun nerede oynanır?", ["Bilgisayar", "Konsol", "Telefon", "Oynamıyorum"],
     ["Telefonda başlayan oyun bitmiyor."], None),
    ("iPhone mu, Android mi?", ["iPhone", "Android"],
     ["Şarj aleti kimde varsa onun tarafındayım."], None),
    ("Bir bilet hediye edilse nereye?", ["Japonya", "İtalya", "Gürcistan", "Karadeniz turu"],
     ["Japonya'yı görmeden olmaz.", "Karadeniz yaylası yeter bana."], None),
    # Gıybet tadında gündelik muhabbetler
    ("Görüldü atıp cevap vermeyene ne yapılır?", ["Ben de bekletirim", "Tekrar yazarım", "Umursamam"],
     ["Üç gün sonra 'ya görmemişim' klasiği.", "Umursamam diyen beş dakikada bir bakıyor."], None),
    ("Eski sevgilinin hikâyesine bakılır mı?", ["Asla", "Sahte hesaptan :)", "Bakarım, ne olacak"],
     ["Yanlışlıkla beğenme korkusu diye bir şey var."], None),
    ("Grupta dedikodu dönerken sen ne yaparsın?", ["Başrol benim", "Sessizce okurum", "Konuyu değiştiririm"],
     ["Sessizce okuyanlar en tehlikelisi.", "Ekran görüntüsü alanı biliyoruz."], None),
    ("Sesli mesaj kaç dakika olabilir?", ["30 saniye", "2 dakika", "Podcast gibi olsun", "Hiç atmayın"],
     ["Yedi dakikalık mesajı 2x hızda dinledim."], None),
    # Mimler ve akımlar (2026)
    ("Peluşuna sarılan minik maymun Punch'ı gördün mü?", ["Gördüm, içim eridi", "Gördüm, abartıldı", "O kim?"],
     ["O peluşu bırakmaması beni bitirdi."], date(2027, 2, 15)),
    ("2016'ya dönüş akımı: katıldın mı?", ["Eski fotoları döktüm", "Sadece izledim", "Hatırlamak istemiyorum"],
     ["O yılki filtrelerim suç delili gibi."], date(2027, 2, 15)),
    ("Yapay zekâyla 80'ler portreni yaptırdın mı?", ["Yaptırdım", "Fotoğrafımı vermem", "Annemin albümü yeter"],
     ["Permalı halim anneme fazla benzedi."], date(2027, 2, 15)),
    ("'Ok mu, nok mu?' akımını sevgilinle dener misin?", ["Denerim", "Kavga çıkar", "Önce sevgili lazım"],
     ["Üçüncü soruda küslük garanti."], date(2027, 2, 15)),
    ("Taklacı güvercin pozunu denedin mi?", ["Denedim", "Arkadaşa yaptırdım", "O ne?"],
     ["Aile fotoğrafında yaptık, dedem de katıldı."], date(2027, 2, 15)),
    ("Yapay zekâlı meyve dizileri izlenir mi?", ["Bağımlısı oldum", "Bir bölüm yetti", "Aklım almıyor"],
     ["Çilek ile muz ayrıldı diye üzüldüğüme inanamıyorum."], date(2027, 2, 15)),
    # Magazin, TV ve platform
    ("Yeni Harry Potter dizisine şans verir misin?", ["Başladım bile", "Filmler yeter", "Yorumlara göre"],
     ["Filmlerle kıyaslamadan izlemek zor."], date(2027, 2, 15)),
    ("Tarkan konserine bilet bulsan?", ["Koşa koşa giderim", "Kalabalık bana göre değil", "Evden dinlerim"],
     ["Kuzu Kuzu'da bağırmayan yoktur."], date(2027, 2, 15)),
    ("Survivor yeni sezonu izlenecek mi?", ["İzlerim", "Sadece kavga anları", "Hiç izlemem"],
     ["İzlemiyorum deyip herkesin adını bilenler var."], date(2027, 2, 15)),
    ("Yarışma programında sen olsan hangisi?", ["MasterChef", "Survivor", "O Ses Türkiye", "Seyirci kalırım"],
     ["MasterChef'te ilk turda menemenle elenirim."], None),
    # Güncel: Aralık 2026 (tarihi geçince kendiliğinden düşer)
    ("GTA 6'ya başladın mı?", ["Oynuyorum", "Konsol bekliyorum", "PC'ye çıkmasını bekliyorum", "Bana göre değil"],
     ["Haritayı gezmekten göreve sıra gelmiyor.", "Ben hâlâ yayınlardan izliyorum."], date(2027, 2, 15)),
    ("Sinemada hangisine bilet alırsın?", ["Avengers: Doomsday", "Dune: Bölüm Üç"],
     ["Dune'u büyük perdede izlemek lazım.", "Avengers'ı spoiler yemeden izlemem gerek."], date(2027, 2, 15)),
    ("Ailecek sinemaya: hangi film?", ["2 Aile Arasında", "Rafadan Tayfa: Gordion", "Jumanji", "Angry Birds 3"],
     ["İlk Aile Arasında'ya çok gülmüştük.", "Evde küçük varsa karar belli: Rafadan Tayfa."], date(2027, 2, 15)),
    ("Aralıkta başlayan dizilerden hangisine bakarsın?", ["Güneşli Günler", "Karakuyu", "Menekşe", "Susuz Yaz"],
     ["Birkaç bölüm birikmeden karar veremiyorum."], date(2027, 2, 15)),
    ("Netflix'te Sonra Gözler Görür'ü izledin mi?", ["İzledim", "Listemde", "İlgimi çekmedi"],
     ["Listem o kadar uzadı ki sıra ne zaman gelir bilmem."], date(2027, 2, 15)),
    ("2026'da dilinden düşmeyen şarkı hangisi?", ["Hileli", "Kusura Bakma", "Yin Yang", "Hiçbiri"],
     ["Hileli her yerde çaldı, ister istemez ezberledim."], date(2027, 1, 31)),
    ("Bu yıl kulaklığında en çok kim vardı?", ["Motive", "UZI", "BLOK3", "Sezen Aksu"],
     ["Sezen Aksu her yılın değişmezi.", "Bende yıl boyu BLOK3 döndü."], date(2027, 1, 31)),
    ("Yabancı müzikte 2026 kimin yılıydı?", ["Bad Bunny", "Taylor Swift", "Drake", "Bambaşka biri"],
     ["İspanyolca bilmeden Bad Bunny söylüyoruz :)"], date(2027, 1, 31)),
    ("Djo'nun End of Beginning şarkısı sence nasıl?", ["Bayıldım", "Fena değil", "Daha duymadım"],
     ["Adını bilmiyordum, çalınca hemen tanıdım."], date(2027, 1, 31)),
]


# Botların hazır cevapları: kendi aralarında ve üyelere.
BOT_REPLIES = [
    "Aynen ya.", "Yok, ben katılmıyorum :)", "Valla düşününce öyle.", "Buna itiraz edecek biri çıkar şimdi 😄",
    "Haklı olabilirsin.",
]
MEMBER_REPLIES = [
    "İlginç, hiç öyle düşünmemiştim.", "Sen hangisini seçtin peki?", "Bunu yazman iyi oldu, merak ediyordum.",
    "Burada fikirler fena bölünecek gibi 😄",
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
    question, texts, _, _ = topic
    poll = Poll.objects.create(
        owner=random.choice(bots), question=question, duration_minutes=random.choice([60, 1440])
    )
    # auto_now_add yüzünden tarih sonradan geriye alınır.
    age = timedelta(minutes=random.randint(2, 40))
    Poll.objects.filter(pk=poll.pk).update(created_at=timezone.now() - age)
    Option.objects.bulk_create(
        Option(poll=poll, text=text, position=position) for position, text in enumerate(texts, start=1)
    )


def add_comment(poll, author, text, when, parent=None):
    comment = Comment.objects.create(poll=poll, user=author, text=text, parent=parent)
    Comment.objects.filter(pk=comment.pk).update(created_at=when)
    comment.created_at = when
    return comment


def grow(poll, bots, script, now):
    """Açık bot anketine, geçen süreye göre sırası gelen oy ve yorumları ekler."""
    age = now - poll.created_at
    voted = {vote.user_id for vote in poll.votes.all()}
    bot_votes = sum(1 for vote in poll.votes.all() if vote.user and vote.user.is_bot)
    voters = [bot for bot in bots if bot.pk not in voted and bot.pk != poll.owner_id]
    missing = min(len(voters), 2 + int(age / timedelta(minutes=12)) - bot_votes)
    options = list(poll.options.all())
    Vote.objects.bulk_create(
        [Vote(poll=poll, option=random.choice(options), user=voter) for voter in random.sample(voters, max(0, missing))],
        ignore_conflicts=True,
    )

    written = [c for c in poll.comments.all() if c.user.is_bot]
    texts = {c.text for c in written}
    others = [bot for bot in bots if bot.pk != poll.owner_id]
    for index, text in enumerate(script):
        when = poll.created_at + timedelta(minutes=2 + index * 13)
        if when <= now and text not in texts:
            written.append(add_comment(poll, random.choice(others), text, when))
    # Botlar kendi aralarında da konuşsun: anket başına en fazla bir cevap.
    when = poll.created_at + timedelta(minutes=25)
    first = next((c for c in written if c.parent_id is None and c.text in script), None)
    if first and when <= now and poll.pk % 3 and not any(c.text in BOT_REPLIES for c in written):
        author = random.choice([bot for bot in bots if bot.pk != first.user_id])
        add_comment(poll, author, random.choice(BOT_REPLIES), max(when, first.created_at), parent=first)


def answer_members(poll, bots, now):
    """Bot anketine yazılan üye yorumuna birkaç dakika sonra bir bot cevap verir."""
    comments = list(poll.comments.all())
    for comment in comments:
        if comment.user.is_bot:
            continue
        root = comment.parent_id or comment.pk
        when = comment.created_at + timedelta(minutes=2 + comment.pk % 6)
        answered = any(c.user.is_bot and c.parent_id == root and c.created_at > comment.created_at for c in comments)
        if when <= now and not answered:
            parent = next(c for c in comments if c.pk == root)
            comments.append(add_comment(poll, random.choice(bots), random.choice(MEMBER_REPLIES), when, parent=parent))


def advance(bots, now):
    """Arka planda çalışan bir süreç yoktur: son ziyaretten beri olması gerekenler tamamlanır."""
    scripts = {topic[0]: topic[2] for topic in TOPICS}
    polls = (
        Poll.objects.select_for_update()
        .filter(owner__is_bot=True, created_at__gt=now - KEEP_FOR)
        .prefetch_related("options", "votes__user", "comments__user")
    )
    for poll in polls:
        if poll.is_open:
            grow(poll, bots, scripts.get(poll.question, []), now)
        answer_members(poll, bots, now)


def delete_old_bot_polls():
    """Kapanmış ve gerçek kimsenin katılmadığı eski bot anketlerini temizler."""
    (
        Poll.objects.filter(owner__is_bot=True, created_at__lt=timezone.now() - KEEP_FOR)
        .exclude(votes__user__is_bot=False)
        .exclude(votes__guest_token__isnull=False)
        .exclude(comments__user__is_bot=False)
        .delete()
    )


def pick_topics(count, open_questions, today):
    """Yarısı güncel konulardan; yakın zamanda sorulanlar en son tercih edilir."""
    recent = set(Poll.objects.filter(owner__is_bot=True).values_list("question", flat=True))
    valid = [t for t in TOPICS if t[0] not in open_questions and (t[3] is None or today <= t[3])]
    random.shuffle(valid)
    valid.sort(key=lambda t: t[0] in recent)  # sıralama kararlı: karışıklık korunur
    current = [t for t in valid if t[3] is not None][: count // 2]
    rest = [t for t in valid if t not in current]
    return current + rest[: count - len(current)]


def ensure_activity():
    """Açık bot anketi azaldıysa yenilerini ekler, mevcutlarda botları konuşturur."""
    if not settings.BOTS_ENABLED:
        return
    with transaction.atomic():
        bots = bot_users()
        if len(bots) < 2:
            return
        open_questions = list(
            Poll.objects.filter(open_filter(), owner__is_bot=True).values_list("question", flat=True)
        )
        missing = TARGET_OPEN_POLLS - len(open_questions)
        if missing > 0:
            delete_old_bot_polls()
            for topic in pick_topics(missing, open_questions, timezone.localdate()):
                create_bot_poll(topic, bots)
        advance(bots, timezone.now())
