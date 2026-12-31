# PC Aktivite Kaydı

**Muhammet Emir Erikci tarafından üretildi.**

Windows için kişisel PC aktivite günlüğü uygulaması.

Windows bilgisayarınızda neler olup bittiğini sonradan görmenizi sağlar: açılan/kapanan uygulamalar,
oturum ve kilit olayları, ön plandaki pencere başlıkları, USB/disk hareketleri ve program kurulum
değişiklikleri. Tüm kayıtlar yalnızca kendi bilgisayarınızda tutulur.

- **Tamamen çevrimdışıdır.** İnternete veya yerel ağa hiçbir veri göndermez. Ağ bağlantısı kurmaz.
  Telemetri, güncelleme kontrolü, bulut yedekleme veya hesap sistemi yoktur.
- **Koyu Cosmic Glass arayüz**, Türkçe, yumuşak animasyonlu zaman çizelgesi.
- **HTML rapor** ve **CSV** dışa aktarma, tarih aralığı seçerek.
- **Yönetici hakkı gerekmez.** Normal kullanıcı olarak çalışır.

## Neler kaydedilmez?

Bu uygulama **asla** aşağıdakileri kaydetmez:

- Şifreler, PIN'ler, kart bilgileri
- Tuş vuruşları (keylogger yoktur, klavye dinlenmez)
- Panoya kopyalanan/yapıştırılan içerik
- Başka uygulamalara yazdığınız metinler, form içerikleri, sohbetler, e-postalar
- Ekran görüntüleri, fotoğraf veya video (ekranla ilgili yalnızca "kilitlendi / kilit açıldı" gibi
  **olay** tutulur)
- Mikrofon, kamera, dosya içerikleri

## Neler kaydedilir?

Tüm kayıtlar zaman damgalıdır ve yalnızca bu bilgisayarda tutulur:

| Tür | Kaydedilen | Nasıl |
| --- | --- | --- |
| **Uygulamalar** | Yeni açılan uygulama/işlem (ad, exe yolu, saat); kapanan uygulama (başlangıç, bitiş, süre) | `psutil` ile işlem listesi izleme |
| **Kurulum değişiklikleri** | Yeni kurulan / kaldırılan programlar (ad, sürüm, yayıncı) | Kayıt Defteri `Uninstall` anahtarlarının karşılaştırılması |
| **Oturumlar** | Oturum açma / kapanma (4624 / 4634), kilitlenme / kilit açma, sistem saati değişimi (4616) | Önce Windows Güvenlik günlüğü (yönetici hakkı varsa); yoksa masaüstü değişimi ve WTS oturum listesiyle yedek algılama |
| **Pencereler** | Ön plandaki pencerenin başlığı ve uygulama adı (değiştikçe) | Win32 `GetForegroundWindow` |
| **USB / disk** | Çıkarılabilir veya yeni takılan disk (sürücü harfi, etiket, boyut); çıkarılan disk | Sürücü harflerinin periyodik karşılaştırılması |

**Kaydedilmeyen bilinçli tercihler:**
- Kendi penceremiz ve kendi işlemimiz kaydedilmez (ayrıca "Kendi penceremi gizle" ayarı vardır).
- Bilinen Windows arka plan servisleri (`svchost.exe`, `RuntimeBroker.exe`, `SearchProtocolHost.exe` vb.)
  listeyi doldurmasın diye atlanır.

## Kurulum

### Hazır EXE (önerilen, Python gerekmez)

1. [Sürümler sayfasından](https://github.com/MuhammetEmirErikci/PCAktiviteKaydi/releases/latest)
   `PCAktiviteKaydi.exe` dosyasını indirin.
2. EXE'yi istediğiniz bir klasöre kopyalayın (ör. `C:\PCAktiviteKaydi\`).
3. `PCAktiviteKaydi.exe` dosyasına çift tıklayın.

> Windows ilk çalıştırmada "Windows korumalı bilgisayarınızı korudu" uyarısı gösterebilir.
> **Ek bilgi → Yine de çalıştır** seçin. EXE bu projenin GitHub Actions ile derlenen sürümüdür.

### Kaynak koddan (Python ile)

1. Python 3.11 veya 3.12'yi (64-bit) kurun: <https://www.python.org/downloads/>
   Kurulum ekranında **"Add python.exe to PATH"** seçeneğini işaretleyin.
2. Bu projeyi indirin veya klonlayın (ör. `C:\PCAktiviteKaydi`).
3. `run.bat` dosyasına çift tıklayın. İlk çalıştırmada eksik paketleri (`PySide6`, `psutil`)
   kendisi kurar ve uygulamayı açar.
   - Elle kurmak isterseniz: `python -m pip install -r requirements.txt`
   - Elle başlatmak için: `pythonw app.py`

İlk açılışta kayıt otomatik başlar (üstteki **Kaydı Durdur** düğmesi ile durdurulabilir).
Pencereyi kapatırsanız uygulama sistem tepsisinde (sağ alttaki simgeler) çalışmaya devam eder.
Tamamen çıkmak için tepsi simgesine sağ tıklayıp **Çıkış**'ı seçin.

## Kayıt yeri

```
%LOCALAPPDATA%\PCAktiviteKaydi\
    aktivite.db      ← SQLite veritabanı (tüm olaylar)
    ayarlar.json     ← küçük ayarlar
```

Dosyayı Notepad ile değil, uygulamanın kendisiyle okuyun. Yedek almak için `aktivite.db`
dosyasını kopyalamanız yeterlidir. Tüm kayıtları silmek için uygulamayı kapatıp bu klasörü silin.
Kayıtlar başka bir bilgisayara veya sunucuya gönderilmez.

## Kullanım

- **▶ Kaydı Başlat / ⏹ Kaydı Durdur:** Arka plan kaydını açar/kapatır. Durum yazısı üstte görünür.
- Komut satırından gizli başlatma: `pythonw app.py --minimized` (açılışta doğrudan tepsiye küçülür).
- **Filtreler:** Tümü / Uygulamalar / Oturumlar / Pencereler / USB. Kendi kayıtlarınız "Tümü"
  listesinde de görünmez.
- **Zaman çizelgesi:** Saat, tür simgesi, başlık ve detay. Yeni kayıtlar yumuşak bir animasyonla
  üste eklenir.
- **Rapor aralığı:** Başlangıç ve bitiş tarihini seçin.
  - **🧾 Rapor al:** Seçilen aralık için okunabilir, yazdırılabilir **HTML raporu** üretir
    (özet sayılar + gün gün tablo).
  - **📄 CSV indir:** Aynı aralığı **CSV** olarak kaydeder (Türkçe Excel ile uyumlu: `;` ayraç,
    UTF-8 BOM).
  - Kaydettikten sonra "Dosyayı aç" düğmesiyle raporu tarayıcıda/Excel'de açabilirsiniz.
- **⚙ Ayarlar:**
  - *Windows açılışında otomatik başla* (varsayılan **kapalı**; kullanıcıya özel
    `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` anahtarına yazılır, yönetici hakkı
    gerekmez)
  - *Kendi penceremi ve kayıtlarımı listede gizle*
  - *Uygulama açılınca kaydı otomatik başlat*
  - *Pencereyi kapatınca sistem tepsisinde çalışmaya devam et*
  - Gizlilik ve çevrimdışı çalışma açıklaması, kayıt klasörünü açma düğmesi

## Geliştirme ve derleme

### Kaynaktan EXE derleme

`build.bat` dosyasına çift tıklayın. PyInstaller kurulur ve `dist\PCAktiviteKaydi.exe` oluşur.
Simge `assets\app.ico` dosyasından alınır. Bu EXE'yi istediğiniz yere kopyalayıp çift tıklayarak
çalıştırabilirsiniz; Python kurulu olması gerekmez.

Elle derleme:

```bat
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name PCAktiviteKaydi ^
  --icon=assets\app.ico --add-data "assets;assets" --add-data "pckayit/assets;pckayit/assets" app.py
```

### GitHub Actions

`.github/workflows/build.yml` akışı `windows-latest` üzerinde EXE'yi derler:

- `v*` etiketi push edilince (ör. `v1.0.0`) veya bir Release yayınlanınca
  `PCAktiviteKaydi.exe` otomatik olarak Release'e eklenir.
- **Actions → Windows EXE Build → Run workflow** ile elle de çalıştırılabilir.

## İzinler ve sınırlamalar

- **Yönetici hakkı gerekmez.** Normal kullanıcı olarak çalışır.
- **Güvenlik günlüğü (Security):** Yalnızca yönetici olarak çalıştırılırsa 4624/4634/4616 olayları
  doğrudan okunur. Normal kullanıcıda bu günlük okunamaz; uygulama bunu sessizce fark eder ve
  kilit/açılma ile oturum değişimlerini masaüstü ve WTS yöntemiyle izler. Yani temel izleme için
  yönetici hakkı şart değildir.
- **USB algılama:** Sürücü harfi alan USB bellekler, harici diskler ve yeni disk bölümleri algılanır.
  Telefonların MTP bağlantısı gibi sürücü harfi olmayan aygıtlar bu yöntemle görünmez.
- **Kurulum algılama:** Klasik `.exe`/`.msi` kurulumları Kayıt Defteri'nden izlenir. Microsoft Store
  uygulamaları bu listede görünmeyebilir.
- **İşlem algılama:** Yalnızca uygulama çalışırken açılıp kapanan işlemler kaydedilir. Çok kısa
  ömürlü işlemler (1,5 saniyeden kısa) yakalanmayabilir.
- **Pencere başlıkları:** Pencere değişince kaydedilir; aynı pencerede kalınan süre ayrıca
  hesaplanmaz.
- Uygulama log tutarken kendini listede göstermez; ayrıca ayarlardan gizleme kapatılsa bile kendi
  işlemi kaydedilmez.
- **Gizlilik:** Veritabanı ve raporlar Windows kullanıcı hesabınızın klasöründe tutulur. Bilgisayarı
  başkalarıyla paylaşıyorsanız işletim sistemi hesap şifrenizi kullanın; rapor dosyalarını
  paylaşmadan önce içeriğini gözden geçirin.

## Güvenlik notları

- Uygulama hiçbir ağ bağlantısı kurmaz; kaynak kodda ağ kütüphanesi kullanılmaz.
- Tüm SQL sorguları parametrelidir.
- HTML raporunda tüm pencere başlıkları, uygulama adları ve detaylar HTML kaçışından geçirilir.
- Uygulama kendi log dosyasına şifre, tuş vuruşu veya pano içeriği yazmaz.
- EXE yalnızca bu depodaki kaynaktan GitHub Actions ile derlenir. Kendi bilgisayarınızda
  `build.bat` ile de derleyebilirsiniz.

## Proje dosyaları

```
app.py                  Giriş noktası
run.bat                 Windows'ta çift tıkla çalıştırma
build.bat               PyInstaller ile tek EXE derleme
requirements.txt        PySide6, psutil
assets/
    app.ico             Uygulama simgesi (256, 128, 64, 48, 32, 16 px)
    app.png             Simge kaynağı (256 px)
    app.svg             Simge kaynağı (vektör)
pckayit/
    paths.py            Veri klasörü ve ayarlar
    storage.py          SQLite olay deposu
    monitor.py          Arka plan izleyicileri (işlem, pencere, oturum, USB, program)
    eventmeta.py        Olay türleri, simgeler, renkler
    theme.py            Cosmic Glass tema, arka plan ve simge
    widgets.py          Zaman çizelgesi kartı ve animasyonlar
    dialogs.py          Ayarlar penceresi
    main_window.py      Ana arayüz
    report.py           HTML rapor ve CSV dışa aktarma
    autostart.py        Windows açılışında başlatma
    main_window_helpers.py  Sayı biçimlendirme
    assets/             Küçük arayüz simgeleri (SVG): tarih oku, onay işareti
.github/workflows/
    build.yml           Windows EXE derleme ve Release akışı
```

## Sorun giderme

- Uygulama açılmıyorsa terminalde `python app.py` komutunu çalıştırın; hata mesajı görünür.
- Rapor/CSV kaydetme penceresi açılmıyorsa Belgeler klasörünüze yazma izniniz olduğundan emin olun.
- Kayıtların hepsi birden silinsin isteniyorsa: uygulamayı tepside **Çıkış** ile kapatın,
  `%LOCALAPPDATA%\PCAktiviteKaydi` klasörünü silin.

---

Muhammet Emir Erikci tarafından üretildi.
