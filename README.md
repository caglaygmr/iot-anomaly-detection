# IoT Anomaly Detection for Thermometer Sensor Data

Bu proje, IoT termometre sensörlerinden alınan veriler (sıcaklık, nem, batarya, linkquality, voltage) üzerinde **Isolation Forest** algoritması ve ek kural tabanlı kontroller ile **anomali tespiti** yapar.

## Özellikler

- **Veri toplama:** MQTT üzerinden gelen JSON verilerini CSV formatında kaydeder (`train_new_topic.py`).
- **Model eğitimi:** Isolation Forest ile anomali tespit modeli oluşturur (`fit_model.py`).
- **Canlı izleme:** MQTT akışından gelen veriler üzerinde model + kural tabanlı anomali tespiti (`detect.py`).
- **Kural tabanlı tespitler:**
  - Sıcaklık, nem, batarya, linkquality ve voltage değerleri için mantıksız aralık kontrolü
  - Ani sıcaklık değişimleri
  - Belirli süre veri gelmeme durumu (timeout)

## Gereksinimler

- Python 3.9+
- MQTT broker erişimi

## Kurulum

```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Yapılandırma

Broker adresi, kullanıcı adı, parola ve topic bilgileri kodda tutulmaz; `.env` dosyasından okunur:

```bash
cp .env.example .env
```

Ardından `.env` dosyasını kendi bilgilerinle doldur. Bu dosya `.gitignore` içindedir, GitHub'a gönderilmez. Özel karakter içeren parolaları tek tırnak içine yaz.

## Kullanım

### 1. Veri toplama

```bash
python train_new_topic.py
```

Gelen sıcaklık, nem ve linkquality değerleri `train_newtopic.csv` dosyasına kaydedilir. Örnek mesaj:

```json
{
  "humidity": 34.5,
  "linkquality": 236,
  "temperature": 25.3
}
```

### 2. Model eğitimi

```bash
python fit_model.py
```

`model.pkl` dosyası oluşturulur. Bariz hatalı veriler eğitimden otomatik olarak çıkarılır.

### 3. Canlı anomali tespiti

```bash
python detect.py
```

Sonuçlar terminalde anlık görüntülenir. Anomaliler `anomalies_log.csv`, normal veriler `normals_log.csv` dosyasına kaydedilir.

Veri, model ve log dosyaları depoya dahil değildir; yukarıdaki adımlarla üretilir.

## Lisans

Bu proje [MIT Lisansı](LICENSE) ile lisanslanmıştır.
