# Kararsızım

Bu dosya projenin tek kaynağıdır. Claude Code her oturumda önce bunu okur, sadece istenen fazı yapar ve faz bitince "Durum" bölümünü günceller.

## Durum

- [x] Faz 1: İskelet ve kullanıcı modeli
- [x] Faz 2: Üyelik
- [x] Faz 3: Anket oluşturma ve listeleme
- [x] Faz 4: Oylama
- [x] Faz 5: Arayüz
- [x] Faz 6: Supabase veritabanı
- [x] Faz 7: Vercel ile yayına alma
- [x] Faz 8: 60 dakikalık anket süresi ve Yeni / Popüler / Kapananlar sekmeleri
- [x] Faz 9: Yorumlar, süre seçimi, paylaşma, etiketli botlar ve güvenlik sınırları
- [x] Faz 10: Yorumlara cevap, zamanla konuşan botlar, güncel konular, alt çizgisiz bağlantılar

### Şu anki hal (27 Aralık 2026)

Fazların hepsi yayında: https://kararsizim-anket.vercel.app (`kararsizim.vercel.app` başkasına aittir).

- **Kod:** https://github.com/gagashtech/kararsizim-app (herkese açık, `origin`). `main` dalına push edince Vercel kendiliğinden yayınlar. Eski `gagashtech/Kararsizim` (`eski`) gizli kalır, ona push edilmez.
- **Depo herkese açıktır:** parola, anahtar, bağlantı adresi veya kişisel e-posta commit edilmez.
- **Vercel ayarları (Production):** `SECRET_KEY`, `DEBUG`, `DATABASE_URL`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `BOTS_ENABLED=True`.
- **Supabase:** tüm tablolarda RLS açık ve politika yok (Django tablo sahibi olarak bağlanır). Yeni tablo eklenirse RLS de açılmalıdır.
- **Migration:** canlı veritabanına yayından **önce**, kullanıcı kendi Terminal'inden session pooler (5432) adresiyle uygular; parola sohbete yazılmaz.
- **Yönetici hesabı** açıldı; uygunsuz anket ve yorumlar `/admin/` üzerinden silinir.
- **Ücret:** proje sahibi ek ücretli servis istemiyor. Yapay zekâ API'si denendi ve kaldırıldı; botlar hazır cümle kullanır.

### Açık kalanlar

- Bot konuları elle yenilenir ("konuları yenile"). Tarihli konular `polls/bots.py` içinde en geç 15 Şubat 2027'de biter. Güncel bilgi internetten doğrulanır; gerçek kişiler hakkında dedikodu eklenmez.
- İsteğe bağlı: parola sıfırlama, gizlilik metni ve hesap silme (KVKK), kayıtta bot koruması, Vercel'de `SECRET_KEY` ve `DATABASE_URL` ayarlarını yalnızca Production'a sınırlamak.
- "Şablon" isteğinin ne olduğu netleşmedi; yapılmadan önce sorulur.

## 1. Proje özeti

Kararsızım, insanların kararsız kaldıkları konuyu diğer kullanıcılara sorduğu bir anket platformudur. Örnek: "Bugün sinemaya mı gitsem, restorana mı?" Soruyu soran 2 ile 5 arasında seçenek ekler, diğer kullanıcılar oy verir.

İlk hedef çalışan bir prototiptir. Basit çözüm her zaman tercih edilir.

### Kesin kurallar

1. Takip sistemi yoktur. Herkes platformdaki tüm anketleri görür ve oylayabilir.
2. Anketleri görmek ve oylamak için üyelik gerekmez.
3. Anket oluşturmak için üyelik zorunludur.
4. Kayıtta e-posta, parola ve kullanıcı adı istenir.
5. Anketlerde sahibinin kullanıcı adı görünür. E-posta hiçbir sayfada, HTML kaynağında veya JSON yanıtında yer almaz (Django yönetim paneli hariç).
6. Bir ankette en az 2, en fazla 5 seçenek olur.

### Varsayılan kararlar

Bunlar proje sahibinin açıkça belirtmediği, prototip için seçilmiş davranışlardır. Proje sahibi bu tabloyu değiştirirse yeni hali geçerlidir.

| Konu | Varsayılan |
|---|---|
| Oy hakkı | Her ankette kişi başı 1 oy, tek seçenek |
| Oy değiştirme | Yok, verilen oy kesindir |
| Sonuçlar | Oy verince görünür. Anket sahibi kendi anketinin sonucunu oy vermeden de görür. Süresi dolan anketin sonucu herkese açıktır |
| Kendi anketine oy verme | Serbest |
| Anket süresi | Soran seçer: 15 dakika, 1 saat (varsayılan) veya 1 gün (`DURATIONS`, `polls/models.py`). Süre dolunca oy verilemez, yorum yazılabilir |
| Yorumlar | Herkes okur, yalnızca üyeler yazar ve cevaplar (tek seviye). Ana yorum silinirse cevapları da silinir. Yazan kendi yorumunu, yönetici her yorumu silebilir |
| Botlar | `BOTS_ENABLED=True` iken `polls/bots.py` açık bot anketi 8'in altına inince yenilerini ekler (güncel film, dizi, müzik konularının son geçerlilik tarihi vardır; liste elle yenilenir). Arayüzde her zaman "bot" etiketi taşırlar, gerçek üyelerin anketlerine dokunmazlar, bot anketlerinde zamanla oy verir, yorum yazar ve üyelerin yorumlarına cevap verirler (cevaplar hazır cümlelerdir, ücretli yapay zekâ servisi kullanılmaz; arka plan süreci yoktur, ziyaret anında tamamlanır), siyaset ve acı olay konuları yoktur |
| Sınırlar | 15 dakikada 5 hatalı giriş (`accounts/backends.py`), saatte 10 anket, dakikada 5 yorum |
| Anketi düzenleme | Yok, çünkü verilmiş oyların anlamı değişir |
| Anketi silme | Sadece sahibi, onay adımıyla |
| Sıralama | Yeni: en yeni üstte. Popüler: en çok oy alan açık anket üstte (sayılar gösterilmez). Kapananlar: en yeni üstte. Sayfa başına 20 anket |
| Giriş yöntemi | E-posta ve parola |

### Prototipte yok

Beğeni, bildirim, profil sayfası, kategori, arama, görsel yükleme, sosyal medya ile giriş, e-posta doğrulama, parola sıfırlama, canlı güncellenen sonuçlar, mobil uygulama. Bunlar için kod, model alanı veya boş altyapı ekleme.

## 2. Teknolojiler

| Katman | Seçim |
|---|---|
| Dil | Python 3.14 |
| Framework | Django 5.2 LTS (`Django>=5.2.8,<5.3`, Python 3.14 desteği 5.2.8 ile geldi) |
| Arayüz | Django template, sade CSS, sade JavaScript. Aynı repo içinde |
| Yerel veritabanı | SQLite (`DATABASE_URL` tanımlı değilse) |
| Canlı veritabanı | Supabase PostgreSQL |
| Yayın | Vercel |
| Paketler | `Django`, `psycopg[binary]`, `dj-database-url`, `python-dotenv` |

Teknik sınırlar:

- React, Vue, Tailwind, Bootstrap, jQuery, npm, Django REST Framework, Celery, Redis ve Docker kullanma.
- Supabase yalnızca PostgreSQL veritabanı olarak kullanılır. Üyelik Django'nun kendi auth sistemiyle yapılır. Supabase Auth ve `supabase-py` kullanılmaz.
- Listede olmayan bir paket gerekiyorsa eklemeden önce nedenini söyle ve onay iste.

## 3. Klasör yapısı

```
kararsizim/
├── CLAUDE.md
├── manage.py
├── requirements.txt
├── .python-version
├── .env.example
├── .gitignore
├── vercel.json            (Faz 7)
├── config/                settings.py, urls.py, wsgi.py
├── accounts/              kullanıcı modeli, kayıt, giriş, çıkış
├── polls/                 anket, seçenek, oy
├── templates/
│   ├── base.html
│   ├── accounts/
│   └── polls/
└── static/
    ├── css/style.css
    └── js/app.js
```

## 4. Veri modeli

### `accounts.User` (`AbstractUser` üzerinden)

| Alan | Kural |
|---|---|
| `email` | Zorunlu, benzersiz, küçük harfe çevrilerek saklanır. `USERNAME_FIELD = "email"` |
| `username` | Zorunlu, benzersiz, 3-20 karakter. Sadece `a-z`, `0-9`, `_`. Küçük harfe çevrilerek saklanır |
| `password` | Django'nun hash sistemi ve varsayılan parola kontrolleri |

- `REQUIRED_FIELDS = ["username"]`
- `createsuperuser` komutunun e-posta ile çalışması için özel bir `UserManager` yaz.
- `AUTH_USER_MODEL = "accounts.User"` **ilk migration'dan önce** tanımlanmalıdır.

### `polls.Poll`

| Alan | Kural |
|---|---|
| `owner` | `User` FK, `CASCADE` |
| `question` | 5-160 karakter |
| `created_at` | Otomatik, indeksli |

### `polls.Option`

| Alan | Kural |
|---|---|
| `poll` | `Poll` FK, `CASCADE`, `related_name="options"` |
| `text` | 1-60 karakter |
| `position` | 1-5, `(poll, position)` benzersiz |

### `polls.Comment`

| Alan | Kural |
|---|---|
| `poll`, `user` | FK, `CASCADE` |
| `text` | En fazla 300 karakter |
| `parent` | Boş olabilir, tek seviye cevap, `CASCADE` |
| `created_at` | Otomatik |

Ayrıca `Poll.duration_minutes`, `User.is_bot` ve hatalı girişleri sayan `accounts.LoginFailure` vardır.

### `polls.Vote`

| Alan | Kural |
|---|---|
| `poll` | `Poll` FK, `CASCADE` |
| `option` | `Option` FK, `CASCADE` |
| `user` | `User` FK, boş olabilir, `CASCADE` |
| `guest_token` | UUID, boş olabilir |
| `created_at` | Otomatik |

Veritabanı kısıtları:

- `user` doluysa `(poll, user)` benzersiz.
- `guest_token` doluysa `(poll, guest_token)` benzersiz.
- `CheckConstraint`: `user` ve `guest_token` alanlarından tam olarak biri dolu olmalı.

Oy sayıları ayrı bir alanda tutulmaz, sorguda `Count` ile hesaplanır.

## 5. Sayfalar

| Adres | İşlev | Erişim |
|---|---|---|
| `/` | Açık anketler (Yeni), kartlardan doğrudan oylama | Herkes |
| `/populer/` | Açık anketler, oy sayısına göre | Herkes |
| `/kapananlar/` | Süresi dolan anketler ve sonuçları | Herkes |
| `/anket/<id>/` | Tek anket, paylaşılabilir bağlantı | Herkes |
| `/anket/<id>/oy/` | Oy verme (sadece POST) | Herkes |
| `/anket/yeni/` | Anket oluşturma | Üye |
| `/anket/<id>/sil/` | GET: onay sayfası, POST: silme | Anket sahibi |
| `/kayit/` | Kayıt | Misafir |
| `/giris/` | Giriş | Misafir |
| `/cikis/` | Çıkış (sadece POST) | Üye |
| `/admin/` | Uygunsuz anketleri silmek için yönetim paneli | Yönetici |

Misafir "Anket oluştur" düğmesine basarsa giriş sayfasına yönlendirilir, girişten veya kayıttan sonra anket oluşturma sayfasına döner. `next` parametresi `url_has_allowed_host_and_scheme` ile doğrulanır.

## 6. Oylama mantığı

1. Üyenin oyu `user` alanıyla kaydedilir.
2. Misafire ilk oyunda rastgele bir UUID üretilir ve imzalı çerezde saklanır (`set_signed_cookie`, 1 yıl, `HttpOnly`, `SameSite=Lax`, canlıda `Secure`). Oy `guest_token` ile kaydedilir.
3. Çerez yoksa veya imzası bozuksa yeni UUID üretilir, hata sayfası gösterilmez.
4. Sunucu, gönderilen seçeneğin gerçekten o ankete ait olduğunu kontrol eder.
5. Kayıt `transaction.atomic()` içinde yapılır. `IntegrityError` gelirse kullanıcıya "Bu ankete zaten oy verdin" mesajı ve mevcut sonuçlar gösterilir.
6. Misafir giriş yapar veya kayıt olursa çerezindeki oylar hesabına aktarılır. Hesap o ankette zaten oy verdiyse misafir oyu silinir.
7. Form JavaScript olmadan da çalışır: POST, ardından yönlendirme. JavaScript varsa `fetch` ile gönderilir ve sonuç sayfa yenilenmeden açılır.
8. Sonuçları görme hakkı olmayan ziyaretçiye oy sayıları HTML veya JSON içinde de gönderilmez.

**Bilinen sınır:** Çerezini silen misafir tekrar oy verebilir. Prototip için kabul edilmiştir. IP ile engelleme yapma, çünkü aynı okul, ev veya mobil ağdaki farklı kişileri de engeller. Aynı şekilde, hesabıyla oy verip çıkış yapan biri aynı tarayıcıdan misafir olarak bir kez daha oy verebilir. Bu da kabul edilmiştir, engellemek için ek kod yazma.

## 7. Arayüz

Hedef kitle gençler. Açık arka plan, canlı renkler, temiz ve ferah bir görünüm. Önce mobil (360 px), sonra masaüstü.

```css
:root {
  --bg: #F7F8FC;
  --surface: #FFFFFF;
  --ink: #1B1B3A;
  --muted: #5C5F7E;
  --line: #E3E6F2;
  --primary: #2F4BFF;   /* üzerinde beyaz yazı */

  /* 1-5. seçenek renkleri, üzerinde --ink yazı */
  --opt-1: #FF5A4F;
  --opt-2: #FFC72E;
  --opt-3: #1FC98B;
  --opt-4: #5B93FF;
  --opt-5: #FF7DBB;
}
```

- **Renk kullanımı:** Zemin ve kartlar sade kalır, canlı renk seçeneklerde ve ana düğmede kullanılır. Her seçenek kendi sıra rengini alır.
- **Öne çıkan an:** Oy verilince seçenek düğmesi sonuç çubuğuna dönüşür. Seçeneğin rengi soldan sağa yüzdesi kadar dolar, yüzde ve oy sayısı görünür, kullanıcının seçimi işaretlenir. Süre yaklaşık 400 ms.
- **Yazı tipi:** Başlıklarda Bricolage Grotesque, metinlerde Figtree (Google Fonts, `latin-ext` dahil). `ğ ş ı İ ö ü ç` harflerini kontrol et.
- **Kart içeriği:** Kullanıcı adı, ne zaman sorulduğu, soru, seçenekler. Toplam oy sayısı yalnızca sonuçlarla birlikte görünür.
- **Dil:** `<html lang="tr">`, `LANGUAGE_CODE = "tr"`, `TIME_ZONE = "Europe/Istanbul"`. Metinler Türkçe, samimi, "sen" diliyle, kısa.
- **Boş durum:** Hiç anket yoksa "Henüz anket yok. İlk soruyu sen sor." ve anket oluşturma düğmesi.
- **Erişilebilirlik:** Yazı kontrastı en az 4.5:1, dokunma alanı en az 44 px, görünür klavye odağı, form alanlarında `label`. Bilgi yalnızca renkle verilmez. `prefers-reduced-motion` açıksa animasyon kapanır.
- **Kaçın:** Degrade zeminler, her yerde gölge, emoji ile süslenmiş başlıklar, karanlık tema.

## 8. Güvenlik

- Tüm POST isteklerinde CSRF koruması açık kalır. `csrf_exempt` kullanma.
- Kullanıcı metinlerinde `|safe` kullanma. JavaScript ile metin yazarken `innerHTML` yerine `textContent` kullan.
- `SECRET_KEY`, `DATABASE_URL` ve parolalar koda, git'e veya sohbet çıktısına yazılmaz. `.env` dosyası `.gitignore` içindedir.
- `DEBUG` varsayılanı `False` olur, yerelde `.env` ile açılır. Canlıda `SECRET_KEY` yoksa uygulama başlamamalıdır.
- Giriş hatasında tek mesaj: "E-posta veya parola hatalı."

## 9. Claude Code çalışma kuralları

1. Yalnızca istenen fazı yap. Sonraki fazın kodunu önceden yazma.
2. Faza başlamadan önce kısa bir plan göster: hangi dosyalar oluşacak veya değişecek.
3. Fazın testlerini yaz ve çalıştır. Test geçmeden faz bitmiş sayılmaz.
4. Faz sonunda dur. Ne yapıldığını, nasıl deneneceğini ve benim yapmam gerekenleri sade Türkçe ile yaz.
5. "Durum" bölümünde biten fazı işaretle.
6. Bu dosyada cevabı olmayan ve davranışı değiştiren bir konu çıkarsa tahmin etme, sor.
7. Kod isimleri İngilizce, arayüz metinleri Türkçe olur. Basit ve okunur kod yaz.
8. Git commit'ini sadece ben isteyince yap.
9. Canlı veritabanında veri silen veya sıfırlayan komutları onayım olmadan çalıştırma.

## 10. Komutlar

İlk kurulum:

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # SECRET_KEY doldurulmalı, yoksa uygulama başlamaz
.venv/bin/python manage.py migrate
```

Günlük kullanım:

```bash
.venv/bin/python manage.py runserver
.venv/bin/python manage.py check
.venv/bin/python manage.py test
.venv/bin/python manage.py test accounts.tests.LoginLogoutTests.test_logout_only_with_post   # tek test
.venv/bin/python manage.py makemigrations
.venv/bin/python manage.py createsuperuser
```

Ayrı bir lint veya build adımı yoktur.

## 11. Mimari notları

- **Küçük harf kuralı alan düzeyindedir.** `accounts/fields.py` e-posta ve kullanıcı adını doğrulamada, kayıtta ve sorguda küçük harfe çevirir; view veya form içinde ayrıca `.lower()` yazılmaz. `User` için `ModelForm` yazarken `field_classes = {}` ver, yoksa Django'nun form sınıfları bu alanları ezer (`accounts/admin.py`, `accounts/forms.py`).
- **`LoginForm` alanının adı `username`** olarak kalmalıdır (`AuthenticationForm` bunu bekler), içeriği e-postadır.
- **`next` akışı:** view bağlama yalnızca doğrulanmış `next` değerini koyar; `base.html`, `accounts/_form.html` ve giriş/kayıt bağlantıları bunu taşır. Yeni yönlendirmelerde `RedirectURLMixin` kullan.
- Misafire özel sayfalar `GuestOnlyMixin` kullanır (`accounts/views.py`).
- URL'ler ad alanlıdır (`accounts:login`, `polls:home`); uygulamaların `urls.py` dosyaları köke bağlanır. Şablonlar uygulama içinde değil, kökteki `templates/` klasöründedir.
- **Sonuç görünürlüğü tek yerdedir:** `polls/voting.py` içindeki `prepare_polls`, oy sayılarını yalnızca görme hakkı varsa nesnelere yazar; anket gösteren her view onu çağırmalıdır.
- `static/js/app.js`, `templates/polls/_options.html` işaretlemesini JSON yanıtından yeniden kurar; biri değişirse diğeri de değişmelidir.
- `str(user)` kullanıcı adını döndürür; e-posta sızmasın diye kullanıcıyı gösterirken bunu kullan.

---

# Fazlar

Her fazın sonundaki istem doğrudan Claude Code'a yapıştırılabilir. Her faz için yeni bir oturum aç.

## Faz 1: İskelet ve kullanıcı modeli

**Yapılacaklar**

- Sanal ortam, `requirements.txt`, `.python-version`, `.gitignore`, `.env.example`
- `config` projesi, `accounts` ve `polls` uygulamaları
- Ortam değişkenlerinden okunan `settings.py`, yerelde SQLite
- Özel `User` modeli, `UserManager`, admin kaydı ve ilk migration
- `base.html`, bölüm 7'deki renk değişkenleriyle `style.css`, basit bir ana sayfa

**Bitti sayılması için**

- `python manage.py runserver` ile ana sayfa açılır ve CSS yüklenir.
- `createsuperuser` e-posta ile çalışır, `/admin/` açılır.
- `python manage.py check` hata vermez, kullanıcı modeli testleri geçer.

**İstem**

> CLAUDE.md dosyasını oku ve sadece Faz 1'i yap. Önce kısa planını göster, onaylayınca başla. Bitince dur ve yerelde nasıl çalıştıracağımı adım adım yaz.

## Faz 2: Üyelik

**Yapılacaklar**

- Kayıt formu: e-posta, kullanıcı adı, parola, parola tekrarı
- Kayıt sonrası otomatik giriş, e-posta ile giriş, POST ile çıkış
- Üst menü: misafire "Giriş yap" ve "Kayıt ol", üyeye kullanıcı adı ve "Çıkış yap"
- Türkçe ve alanın yanında görünen hata mesajları
- Güvenli `next` yönlendirmesi

**Bitti sayılması için**

- `Ali@x.com` ve `ali@x.com` aynı hesap sayılır. `Ayse` ve `ayse` aynı kullanıcı adı sayılır.
- Kullanılan e-posta veya kullanıcı adı ile kayıt reddedilir.
- Başka siteye yönlendiren `next` değeri yok sayılır.
- Yukarıdakilerin testleri geçer.

**İstem**

> CLAUDE.md dosyasını oku ve sadece Faz 2'yi yap. Önce kısa planını göster, onaylayınca başla. Testleri çalıştır, bitince dur.

## Faz 3: Anket oluşturma ve listeleme

**Yapılacaklar**

- `Poll` ve `Option` modelleri, migration, admin kaydı
- Oluşturma formu: 2 seçenek alanı açık gelir, "Seçenek ekle" ile 5'e kadar çıkar, 2'nin altına inmez. JavaScript kapalıysa 5 alan da görünür, boş kalanlar yok sayılır
- Anket ve seçenekler tek `transaction.atomic()` içinde kaydedilir
- Ana sayfa akışı, sayfalama, anket detay sayfası
- Anket silme ve onay sayfası

**Bitti sayılması için**

- 1 veya 6 seçenek sunucu tarafında reddedilir.
- Boş veya aynı seçenekler reddedilir (büyük/küçük harf ve baştaki/sondaki boşluk farkı sayılmaz).
- Hatalı formda yazılan metinler kaybolmaz.
- Misafir anket oluşturamaz, başkasının anketi silinemez.
- Hiçbir sayfada e-posta görünmez. Bunun için test yazılır.
- Akıştaki sorgu sayısı anket sayısıyla artmaz (`select_related`, `prefetch_related`).

**İstem**

> CLAUDE.md dosyasını oku ve sadece Faz 3'ü yap. Oylama Faz 4'te gelecek, şimdi ekleme. Önce kısa planını göster, onaylayınca başla. Testleri çalıştır, bitince dur.

## Faz 4: Oylama

**Yapılacaklar**

- `Vote` modeli ve bölüm 4'teki kısıtlar
- Bölüm 6'daki oylama mantığının tamamı
- Akışta ve detay sayfasında oylama ve sonuç gösterimi
- `fetch` ile sayfa yenilenmeden oylama

**Bitti sayılması için**

- Üye ve misafir aynı ankete ikinci kez oy veremez.
- Başka anketin seçeneğiyle oy verilemez.
- Misafir oyları girişte hesaba aktarılır, çift sayım olmaz.
- Oy vermemiş ziyaretçiye gönderilen HTML'de sonuç bulunmaz. Anket sahibi sonucu görür.
- JavaScript kapalıyken oylama çalışır.
- Hiç oy yokken yüzde hesabı hata vermez.
- Akıştaki sorgu sayısı anket sayısıyla artmaz.

**İstem**

> CLAUDE.md dosyasını oku ve sadece Faz 4'ü yap. Bölüm 6'daki her madde için test yaz. Önce kısa planını göster, onaylayınca başla. Bitince dur ve misafir ile üye oylamasını tarayıcıda nasıl deneyeceğimi yaz.

## Faz 5: Arayüz

**Yapılacaklar**

- Bölüm 7'deki tasarımı tüm sayfalara uygula
- Seçenek düğmesinin sonuç çubuğuna dönüşme animasyonu
- Boş durum, hata mesajları, yükleniyor durumu, 404 ve 500 sayfaları
- Favicon ve sayfa başlıkları

**Bitti sayılması için**

- 360, 768 ve 1280 px genişlikte yatay kaydırma veya taşan metin yok.
- 160 karakterlik soru ve 60 karakterlik seçenekler düzeni bozmaz.
- Tüm akış yalnızca klavye ile kullanılabilir.
- Önceki fazların testleri hâlâ geçer.

**İstem**

> CLAUDE.md dosyasını oku ve sadece Faz 5'i yap. İş mantığını değiştirme, sadece arayüz üzerinde çalış. Önce ana sayfayı bitirip bana göster, onaylayınca diğer sayfalara geç.

## Faz 6: Supabase veritabanı

### Benim yapacaklarım

1. Supabase'de proje oluştur. Türkiye'ye yakın bir Avrupa bölgesi seç (örneğin Frankfurt).
2. Supabase ayarlarından **Data API'yi kapat.** Uygulama veritabanına Django üzerinden bağlandığı için buna ihtiyaç yok. Açık kalırsa ve tablolarda RLS kapalıysa, e-postaların bulunduğu kullanıcı tablosu dışarıdan okunabilir hale gelebilir.
3. "Connect" penceresinden iki bağlantı adresini kopyala:
   - **Transaction pooler, port 6543:** canlı uygulama için (Faz 7)
   - **Session pooler, port 5432:** migration için
4. Parolada `&`, `#`, `?` gibi karakterler varsa adres içinde URL kodlaması yap.
5. Adresleri ve parolayı sohbete yazma.

### Claude Code'un yapacakları

- `dj-database-url` ayarı: `conn_max_age=0`, `ssl_require=True`, `disable_server_side_cursors=True`. Transaction pooler prepared statement desteklemediği için `prepare_threshold` değeri `None` olur. Bu ayarlar SQLite kullanılırken uygulanmaz.
- Migration'ı session pooler adresiyle yerelden nasıl çalıştıracağımı adım adım yaz.
- `DATABASE_URL` Supabase'i gösterirken test çalıştırma.

**Bitti sayılması için**

- Migration'lar Supabase'de uygulanmış.
- Yerelde Supabase veritabanıyla kayıt, giriş, anket oluşturma, üye oyu ve misafir oyu çalışır.
- Supabase Security Advisor'da dışarı açık tablo uyarısı kalmaz.

**İstem**

> CLAUDE.md dosyasını oku ve sadece Faz 6'yı yap. Supabase'in güncel resmi dokümanlarını kontrol et. Benim yapmam gereken adımları sırayla anlat ve her adımda bekle. Gizli değerleri benden sohbette isteme.

## Faz 7: Vercel ile yayına alma

### Benim yapacaklarım

1. Kodu GitHub'a gönder ve repoyu Vercel'e bağla.
2. Aşağıdaki değişkenleri Vercel'de Production ortamına ekle. Değerleri sohbete yazma.

| Değişken | Değer |
|---|---|
| `SECRET_KEY` | Yeni üretilmiş uzun rastgele değer |
| `DEBUG` | `False` |
| `DATABASE_URL` | Transaction pooler adresi (6543) |
| `ALLOWED_HOSTS` | `proje-adi.vercel.app` |
| `CSRF_TRUSTED_ORIGINS` | `https://proje-adi.vercel.app` |

### Claude Code'un yapacakları

- `STATIC_ROOT = BASE_DIR / "staticfiles"`. Vercel `collectstatic` komutunu kendisi çalıştırır ve dosyaları CDN'den sunar. Ayrı build betiği veya WhiteNoise ekleme.
- Vercel `manage.py` ve `WSGI_APPLICATION` üzerinden projeyi kendisi tanır. `vercel.json` içinde eski `builds` ve `routes` yapısını kullanma. Dosyada yalnızca Supabase ile aynı bölgeyi seç (Frankfurt için `"regions": ["fra1"]`).
- Canlı ortam için `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_PROXY_SSL_HEADER`
- Build sırasında otomatik migration çalıştırma.
- `python manage.py check --deploy` çıktısını incele ve uyarıları açıkla.

**Bitti sayılması için**

- Canlı adreste kayıt, giriş, anket oluşturma, üye oyu ve misafir oyu çalışır.
- CSS, JavaScript ve admin sayfasının stilleri yüklenir.
- Hata sayfasında teknik ayrıntı görünmez.

**İstem**

> CLAUDE.md dosyasını oku ve sadece Faz 7'yi yap. Vercel'in güncel resmi dokümanlarını kontrol et. Benim yapmam gereken adımları sırayla anlat ve her adımda bekle. Gizli değerleri benden sohbette isteme.

**Kaynaklar**

- https://vercel.com/docs/frameworks/full-stack/django
- https://supabase.com/docs/guides/database/connecting-to-postgres

## Faz 8: Anket süresi ve sekmeler

**Yapılacaklar**

- Her anket oluşturulduktan 60 dakika sonra kapanır. Süre `created_at` üzerinden hesaplanır, ayrı alan veya zamanlanmış görev yoktur
- Ana sayfada Yeni, Popüler ve Kapananlar sekmeleri
- Kartta kalan süre ("32 dk kaldı") veya "Süresi doldu"

**Bitti sayılması için**

- Süresi dolan ankete üye de misafir de oy veremez.
- Kapanan anketin sonucunu herkes görür.
- Popüler sekmesi açık anketleri oy sayısına göre sıralar, sayıları sızdırmaz.
- Önceki fazların testleri hâlâ geçer.

---

## Prototipten sonra

Siteyi geniş kitleye duyurmadan önce ele alınacaklar:

1. Parola sıfırlama ve e-posta doğrulama (e-posta servisi gerekir)
2. Şikayet etme düğmesi ve içerik kuralları
3. Kayıt ve oylamada istek sınırlama, bot koruması (giriş, anket ve yorum sınırları yapıldı)
4. Gizlilik metni, çerez bilgilendirmesi ve hesap silme (KVKK)

Kullanıcı ilgisine göre eklenebilecekler: kategoriler, arama.
