# IoT Anomaly Detection for Thermometer Sensor Data

Bu proje, IoT termometre sensörlerinden alınan veriler (sıcaklık, nem, batarya, linkquality, voltage) üzerinde **Isolation Forest** algoritması ve ek kural tabanlı kontroller ile **anomali tespiti** yapar.

## Özellikler

- **Masaüstü uygulaması:** canlı sıcaklık ve nem grafikleri, işaretlenen anomaliler ve anomali listesi (`app.py`).
- **Kendi sensörünle çalışır:** MQTT bilgilerini girip bağlanman yeterli. TLS desteklenir.
- **Otomatik öğrenme:** sensörün normal değerlerini kendisi öğrenir ve zamanla günceller; kullanıcının bir şey eğitmesi gerekmez.
- **Kural tabanlı tespitler:**
  - Sıcaklık, nem, batarya, linkquality ve voltage değerleri için mantıksız aralık kontrolü
  - Ani sıcaklık değişimleri
  - Belirli süre veri gelmeme durumu (timeout)

## İndir (Mac)

[**IoT Anomali'yi indir**](https://github.com/caglaygmr/iot-anomaly-detection/releases/latest): Apple Silicon (M1 ve üstü) işlemcili, macOS 12.3 veya daha yeni Mac'ler için. Python kurmak gerekmez.

Uygulama Apple tarafından onaylanmadığı için ilk açılışta uyarı çıkar. **Sistem Ayarları → Gizlilik ve Güvenlik** bölümünden **Yine de Aç**'a basman yeterlidir.

## Kaynak koddan kurulum

Python 3.10+ gerekir.

```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Kullanım

```bash
python app.py
```

1. Sunucu (broker) adresini, portu, gerekiyorsa kullanıcı adı ve parolayı, ardından sensörün yayınını (topic) gir.
2. **Bağlan**'a bas. Ölçümler canlı grafikte görünür, sorunlar kırmızı işaretlenir ve listelenir.

Uygulama ilk 200 ölçümle sensörü tanır; bu sırada yalnızca belirgin sorunlarda uyarır ve ortamın normal durumda olması önemlidir. Sonrasında ölçüm sayısı iki katına çıktıkça kendini yeniler. Farklı bir sensöre bağlanınca onu ayrıca öğrenir.

Sensör mesajları JSON olmalı ve `temperature` veya `humidity` alanı içermelidir (Zigbee2MQTT bu biçimi kullanır).

Bağlantı bilgileri kodda tutulmaz; `.gitignore` içindeki `.env` dosyasına yazılır. Elle doldurmak için `.env.example` dosyasını `.env` olarak kopyala.

### Çift tıklanan uygulama oluşturma

```bash
pip install -r requirements-dev.txt
python build_app.py
```

Uygulama `dist/` klasöründe oluşur. Paketlenmiş uygulama ayar, veri ve modelini macOS'te `~/Library/Application Support/IoT Anomali`, Windows'ta `%APPDATA%\IoT Anomali` klasöründe tutar.

### Terminalden kullanım

```bash
python train_new_topic.py   # eğitim verisi topla
python fit_model.py         # modeli eğit
python detect.py            # canlı tespit
```

Örnek mesaj:

```json
{"temperature": 25.3, "humidity": 34.5, "linkquality": 236}
```

Cihaz adı mesajdaki `device`, `mac` veya `sensor_id` alanından, yoksa topic'in son parçasından alınır. Veri, model ve log dosyaları depoya dahil değildir.

## Testler

```bash
pip install -r requirements-dev.txt
pytest
```

## Lisans

Bu proje [MIT Lisansı](LICENSE) ile lisanslanmıştır.
