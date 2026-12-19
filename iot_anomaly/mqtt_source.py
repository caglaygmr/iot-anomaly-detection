"""MQTT bağlantısı. Geri çağrılar paho'nun ağ iş parçacığında çalışır."""

import certifi
import paho.mqtt.client as mqtt

from .readings import parse_message


class MqttSource:
    def __init__(self, settings, on_reading, on_status):
        """on_status(durum, mesaj): durum 'connected', 'waiting' ya da 'error' olur."""
        self.settings = settings
        self.on_reading = on_reading
        self.on_status = on_status
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
        if settings.username:
            self.client.username_pw_set(settings.username, settings.password or None)
        if settings.tls:
            self.client.tls_set(ca_certs=certifi.where())
        self.client.on_connect = self._on_connect
        self.client.on_connect_fail = lambda *_: on_status("waiting", "Sunucuya ulaşılamıyor")
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            self.on_status("error", "Sunucu bağlantıyı reddetti. Kullanıcı adını ve parolayı kontrol et.")
            return
        for topic in self.settings.topics:
            client.subscribe(topic)
        self.on_status("connected", "Bağlandı")

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            self.on_status("waiting", "Bağlantı koptu, yeniden deneniyor…")

    def _on_message(self, client, userdata, message):
        reading = parse_message(message.topic, message.payload)
        if reading:
            self.on_reading(reading)

    def start(self):
        """Arka planda bağlanır, koparsa yeniden dener."""
        self.client.connect_async(self.settings.host, self.settings.port, keepalive=60)
        self.client.loop_start()

    def stop(self):
        self.client.disconnect()
        self.client.loop_stop()
