"""
Durum Makinesi (State Machine) — OfficeAssistant

Her kareyi bağımsız değerlendirmek yerine durumu takip eder.
2 sn öne eğilmek ile 30 sn eğik kalmak farklı tepki alır.

C++ karşılığı: enum class State + switch-case
"""

import time


class PostureStateMachine:
    """Postür durum makinesi — bağlamı hatırlar."""

    # Durumlar
    CALISMA = "CALISMA"     # Dik oturuyor, ekrana bakıyor
    DIKKAT = "DIKKAT"       # Postür bozulmaya başladı
    UYARI = "UYARI"         # Uzun süre bozuk — bildirim gönder
    MOLA = "MOLA"           # Kişi tespit edilemiyor
    UZUN_MOLA = "UZUN_MOLA" # 5 dk'dan fazla uzakta

    def __init__(self, dikkat_timeout=10.0, mola_timeout=300.0):
        """
        Args:
            dikkat_timeout: DIKKAT → UYARI geçişi için bekleme süresi (sn)
            mola_timeout: MOLA → UZUN_MOLA geçişi için bekleme süresi (sn)
        """
        self.dikkat_timeout = dikkat_timeout
        self.mola_timeout = mola_timeout

        self.state = self.CALISMA
        self.state_enter_time = time.time()
        self._last_notification_reason = None

    def _transition(self, new_state: str):
        """Durumu değiştir ve zamanlayıcıyı sıfırla."""
        if self.state != new_state:
            self.state = new_state
            self.state_enter_time = time.time()

    def time_in_state(self) -> float:
        """Mevcut durumda geçen süre (sn)."""
        return time.time() - self.state_enter_time

    def update(self, posture_ok: bool, face_visible: bool,
               head_tilt_ok: bool, face_direction_ok: bool = True) -> tuple:
        """
        Her karede çağrılır.

        Args:
            posture_ok: Postür açısı iyi aralıkta mı?
            face_visible: Yüz/iskelet tespit ediliyor mu?
            head_tilt_ok: Baş dikey pozisyonu normal mi?
            face_direction_ok: Yüz ekran yönünde mü?

        Returns:
            (state, notification_message | None)
            notification_message sadece UYARI durumuna ilk geçişte döner.
        """
        notification = None
        now = time.time()
        elapsed = now - self.state_enter_time

        # ─── Kişi görünmüyorsa → MOLA ───
        if not face_visible:
            if self.state != self.MOLA and self.state != self.UZUN_MOLA:
                self._transition(self.MOLA)
            elif self.state == self.MOLA and elapsed >= self.mola_timeout:
                self._transition(self.UZUN_MOLA)
                notification = "Uzun suredir uzaktasiniz. Mola mi veriyorsunuz?"
            return (self.state, notification)

        # ─── Kişi görünüyor ───
        everything_ok = posture_ok and head_tilt_ok and face_direction_ok

        if self.state == self.MOLA or self.state == self.UZUN_MOLA:
            # Geri döndü
            self._transition(self.CALISMA)
            return (self.state, None)

        if self.state == self.CALISMA:
            if not everything_ok:
                self._transition(self.DIKKAT)
            return (self.state, None)

        if self.state == self.DIKKAT:
            if everything_ok:
                # Düzeldi
                self._transition(self.CALISMA)
            elif elapsed >= self.dikkat_timeout:
                # Yeterince uzun bozuk kaldı
                self._transition(self.UYARI)
                # Uyarı sebebini belirle
                reasons = []
                if not posture_ok:
                    reasons.append("Duzgun otur")
                if not head_tilt_ok:
                    reasons.append("Basini duzelt")
                notification = " & ".join(reasons) + "!"
            return (self.state, notification)

        if self.state == self.UYARI:
            if everything_ok:
                # Düzeldi — çalışmaya dön
                self._transition(self.CALISMA)
            elif elapsed >= self.dikkat_timeout:
                # Hâlâ düzelmedi — tekrar uyar
                self.state_enter_time = now  # Zamanlayıcıyı sıfırla
                reasons = []
                if not posture_ok:
                    reasons.append("Duzgun otur")
                if not head_tilt_ok:
                    reasons.append("Basini duzelt")
                notification = " & ".join(reasons) + "! (tekrar)"
            return (self.state, notification)

        return (self.state, None)

    def get_state_display(self) -> tuple:
        """
        Duruma göre renk ve metin döndür (CV2 için).

        Returns:
            (bgr_color, display_text)
        """
        state_info = {
            self.CALISMA:   ((0, 255, 0),     "CALISMA"),
            self.DIKKAT:    ((0, 165, 255),   f"DIKKAT ({int(self.dikkat_timeout - self.time_in_state())}s)"),
            self.UYARI:     ((0, 0, 255),     "UYARI!"),
            self.MOLA:      ((255, 200, 0),   "MOLA"),
            self.UZUN_MOLA: ((128, 128, 128), "UZUN MOLA"),
        }

        color, text = state_info.get(self.state, ((255, 255, 255), self.state))

        # DIKKAT durumunda kalan süreyi düzelt (negatif olmasın)
        if self.state == self.DIKKAT:
            remaining = max(0, int(self.dikkat_timeout - self.time_in_state()))
            text = f"DIKKAT ({remaining}s)"

        return (color, text)
