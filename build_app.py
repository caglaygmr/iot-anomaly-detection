"""Çift tıklanarak açılan uygulamayı dist/ klasöründe oluşturur."""

import PyInstaller.__main__

from iot_anomaly.settings import APP_NAME

PyInstaller.__main__.run([
    "app.py", "--name", APP_NAME, "--windowed", "--noconfirm",
    "--osx-bundle-identifier", "io.github.caglaygmr.iot-anomali",
    "--exclude-module", "tkinter", "--exclude-module", "matplotlib", "--exclude-module", "pytest",
])
