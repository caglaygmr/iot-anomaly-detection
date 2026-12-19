"""Masaüstü uygulamasını başlatır."""

import multiprocessing
import sys

if __name__ == "__main__":
    # Paketlenmiş uygulamada yardımcı süreçler aynı dosyayla başlar. Bu çağrı arayüz
    # yüklenmeden önce yapılmazsa her yardımcı süreç yeni bir pencere açar.
    multiprocessing.freeze_support()

    from iot_anomaly.gui import main

    sys.exit(main())
