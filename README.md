# Vuno Çeviri

Oyunlar, görsel romanlar ve videolardaki metinleri ekrandan algılayarak anlık olarak farklı dillere çeviren masaüstü çeviri aracı.

Çevrilen metinleri ekranda altyazı olarak gösterir. İstersen karakterlere farklı yapay zekâ sesleri atayarak diyalogları Türkçe seslendirebilirsin.

## Özellikler

### Karakter bazlı seslendirme

Vuno Çeviri, diyaloglarda geçen karakter isimlerini algılayarak karakterleri ayrı ayrı takip eder.

Örneğin:

* Mia → Kadın sesi
* Barney → Erkek sesi
* Isaac → Erkek sesi

**Dublaj Ayarları** üzerinden her karakter için farklı bir ses seçebilir veya yeni karakter ekleyebilirsin. Yeni karakterler konuştuğunda listeye otomatik olarak eklenir.

### Canlı ekran çevirisi

Çevrilecek diyalog alanını bir kez seçtikten sonra Vuno Çeviri bu bölgedeki metinleri takip ederek Türkçeye çevirir.

İstersen canlı çeviriyi kapatıp yalnızca seçtiğin bölgeyi tek seferlik çevirebilirsin.

### Altyazıyı hızlıca gizleme

Canlı çeviriyi durdurduğunda oluşturulan altyazı ekrandan kaldırılır.

Ayrıca altyazının üzerine sağ tıklayarak gösterimi anında kapatabilirsin.

### 18+ içerik desteği

Yetişkin içerikli oyun ve diyaloglarda çeviriyi gereksiz şekilde yumuşatmadan, metnin anlamını ve konuşma tarzını koruyacak şekilde Türkçeye aktarmayı hedefler.

### Konuşma geçmişi

Kaçırdığın diyaloglar **F10** ile açılan geçmiş bölümünde tutulur.

Geçmiş içinde arama yapabilir ve metinleri panoya kopyalayabilirsin.

### Sinema tipi altyazı

Çeviri metinleri şeffaf arka plan üzerinde, okunabilirliği artırmak için konturlu altyazı biçiminde gösterilir.

## Kısayollar

* **F8:** Çevrilecek ekran bölgesini seç
* **F9:** Seçili bölgeyi tek seferlik çevir
* **F10:** Konuşma geçmişini aç / kapat
* **Sağ tık:** Altyazıyı gizle
* **ESC:** Bölge seçimini iptal et

## Kullanım

1. Klasördeki `run.bat` dosyasını çalıştır.
2. **F8** ile oyundaki diyalog alanını seç.
3. Canlı çeviriyi başlat.
4. İstersen karakterlere farklı sesler atayarak Türkçe dublajı etkinleştir.

```bash
python main.py
```

---

## 📄 Lisans & Kullanım Koşulları

Vuno Çeviri, tescilli (kapalı kaynak) ve son kullanıcılar için tamamen **Ücretsiz (Freeware)** bir masaüstü yardımcı yazılımıdır.
Yazılımın kaynak kodları, algoritmaları ve fikri mülkiyet hakları münhasıran Vunera'ya aittir.

* Ekran yakalama ve OCR işlemleri yerel donanımınızda çalışır, görsel veya metin verileriniz sunuculara kaydedilmez.
* Çevrilen oyunların ve görsel romanların fikri mülkiyeti kendi yapımcılarına aittir.
* Detaylı kullanım koşulları, garanti reddi ve sorumluluk sınırlamaları için [`LICENSE`](LICENSE) ve üçüncü taraf kütüphanelerin lisans bildirimleri için [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md) dosyalarına göz atabilirsiniz.
