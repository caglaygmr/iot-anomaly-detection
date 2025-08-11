# IoT Anomaly Detection for Thermometer Sensor Data

Bu proje, IoT termometre sensörlerinden alınan veriler (sıcaklık, nem, batarya, linkquality, voltage) üzerinde **Isolation Forest** algoritması ve ek kural tabanlı kontroller ile **anomali tespiti** yapar.

## Özellikler
- **Veri toplama:** MQTT üzerinden gelen JSON verilerini CSV formatında kaydeder.
- **Model eğitimi:** Isolation Forest ile anomali tespit modeli oluşturur (`fit_model.py`).
- **Canlı izleme:** MQTT akışından gelen veriler üzerinde model + kural tabanlı anomali tespiti (`detect.py`).
- **Kural tabanlı tespitler:**
  - Sıcaklık, nem, batarya, linkquality ve voltage değerleri için mantıksız aralık kontrolü
  - Ani sıcaklık değişimleri
  - Belirli süre veri gelmeme durumu (timeout)

## Gereksinimler
- Python 3.8+
- MQTT broker erişimi
- Aşağıdaki Python paketleri:
  ```bash
  pip install pandas numpy scikit-learn paho-mqtt joblib
  '' 


  📋 Kullanım
  
1️⃣ Sanal Ortam Oluşturma ve Bağımlılıkları Yükleme

python -m venv venv
source venv/bin/activate  # macOS / Linux
venv\Scripts\activate     # Windows

pip install -r requirements.txt

2️⃣ Veri Toplama

python train_new_topic.py
	
 •	MQTT’den gelen veriler train_newtopic.csv dosyasına kaydedilir.
	•	JSON veri formatı örneği:
 {
  "battery": 92,
  "humidity": 34.5,
  "linkquality": 236,
  "temperature": 25.3,
  "voltage": 2900
}

3️⃣ Model Eğitimi

python fit_model.py

 •	model.pkl dosyası oluşturulur.
	•	Eğitim sırasında bariz hatalı veriler otomatik olarak hariç tutulur.
 
 4️⃣ Canlı Anomali Tespiti

 python detect.py
 
  •	Terminalde anomali tespitleri anlık görüntülenir.
	•	Anomaliler anomalies_log.csv dosyasına kaydedilir.
	•	Normal veriler normals_log.csv dosyasına kaydedilir.
 
 📜 Lisans

Bu proje MIT Lisansı ile lisanslanmıştır.
