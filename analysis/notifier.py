"""
Masaüstü Bildirim Modülü — OfficeAssistant

plyer ile cross-platform bildirim gönderir.
Cooldown mekanizması ile spam engellenir.

C++ karşılığı: Windows → Shell_NotifyIcon, Linux → libnotify
"""

import time

try:
    from plyer import notification
    PLYER_AVAILABLE = True
except ImportError:
    PLYER_AVAILABLE = False
    print("[UYARI] plyer yüklü değil — bildirimler devre dışı. pip install plyer")


class DesktopNotifier:
    """Masaüstü bildirim yöneticisi — cooldown ile spam engelleme."""

    def __init__(self, cooldown: float = 60.0):
        """
        Args:
            cooldown: Aynı tür bildirim arasında minimum bekleme süresi (sn)
        """
        self.cooldown = cooldown
        self._last_notification_time = 0
        self._notification_count = 0

    def notify(self, title: str, message: str, force: bool = False) -> bool:
        """
        Bildirim gönder (cooldown kontrolü ile).

        Args:
            title: Bildirim başlığı
            message: Bildirim mesajı
            force: True ise cooldown'u atla

        Returns:
            Bildirim gönderildiyse True
        """
        now = time.time()

        # Cooldown kontrolü
        if not force and (now - self._last_notification_time) < self.cooldown:
            return False

        if not PLYER_AVAILABLE:
            # plyer yoksa terminale yazdır
            print(f"[BİLDİRİM] {title}: {message}")
            self._last_notification_time = now
            self._notification_count += 1
            return True

        try:
            notification.notify(
                title=title,
                message=message,
                app_name="OfficeAssistant",
                timeout=5  # 5 saniye görünür
            )
            self._last_notification_time = now
            self._notification_count += 1
            return True
        except Exception as e:
            print(f"[HATA] Bildirim gönderilemedi: {e}")
            return False

    def get_notification_count(self) -> int:
        """Bu oturumdaki toplam bildirim sayısı."""
        return self._notification_count
