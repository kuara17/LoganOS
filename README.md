# LoganOS

**Renault ve Dacia araçları için geliştirilen, OEM çizgisinde Android dijital kokpit projesi.**

LoganOS; desteklenen OBD-II araç verilerini, sürüş bilgisayarını, isteğe bağlı bakım takibini ve farklı kokpit görünümlerini tek bir araç içi arayüzde bir araya getirir.

[**En güncel beta APK'yı indir**](https://kuara17.github.io/LoganOS/download.html) · [Sürüm notları](https://github.com/kuara17/LoganOS/releases) · [GitHub deposu](https://github.com/kuara17/LoganOS)

> **Sürüm kanalı:** Beta — geliştirme devam ediyor. İndirme bağlantısı, GitHub'da yayımlanmış en yeni APK'yı (beta yayınları dâhil) otomatik olarak bulur. Eski sürüme sabitlenmiş bir bağlantı kullanılmaz.

## LoganOS görünümü — 4.22.37

Ekran görüntüleri 1280×720 çözünürlükte LoganOS uygulamasından alınmıştır. DEMO ibaresi simülasyon verilerini belirtir.

### Premium Drive

![Premium Drive — Perspektif yol ve sürüş bilgileri](docs/assets/screenshots/premium-drive-demo.png)

### Dijital Modern Hareketli

![Dijital Modern Hareketli — Hız, hareketli yol ve telemetri](docs/assets/screenshots/digital-modern-demo.png)

### Klasik Gösterge

![Klasik Gösterge — Sol hız, merkez yol ve sağ devir göstergesi](docs/assets/screenshots/classic-demo.png)

### Sürüş Merkezi

![Sürüş Merkezi — Aktif DEMO sürüş özeti](docs/assets/screenshots/trip-demo.png)

### Teknik Veriler

![Teknik Veriler — DEMO teknik değerler](docs/assets/screenshots/technical-demo.png)

### Navigasyon

![Navigasyon — Yerel DEMO harita ve araç bilgileri](docs/assets/screenshots/navigation-demo.png)

## Özellikler

- **Dijital kokpit:** Araç içinde kullanılmak üzere tasarlanan, Renault/Dacia çizgisine yakın kokpit arayüzleri.
- **Farklı kokpit görünümleri:** Klasik Gösterge, Dijital Standart Hareketli, Dijital Modern Hareketli ve Premium Drive.
- **OBD-II araç verileri:** ECU, protokol ve adaptörün desteklediği canlı araç parametreleri.
- **Sürüş bilgisayarı:** Sürüş ve yolculuk bilgilerinin takibi.
- **Bakım ve servis:** Kullanıcının etkinleştirip devre dışı bırakabildiği bakım kalemleri, düzenlenebilir kilometre/zaman aralıkları ve servis geçmişi.
- **Ayrı navigasyon ekranı:** Navigasyon gerektiğinde açılır; ana kokpit alanını sürekli haritayla doldurmaz.

## Navigasyon yaklaşımı

Navigasyon gerektiğinde ayrı bir görünümde açılacak şekilde konumlandırılır; ana kokpit sürekli haritayla kaplanmaz. Premium Drive ayarlarından araç sahnesi ve müzik odaklı iki navigasyon yerleşimi seçilebilir. Yerel DEMO harita, örnek sokak ve rota çizgisi ile gösterilir. Gerçek navigasyon davranışı seçilen kaynak ve cihaz izinlerine bağlıdır.

## Uyumluluk

- **Android:** Minimum Android 8.0 (API 26).
- **Araç:** Renault ve Dacia modelleri hedeflenir. Her model, motor, ECU veya donanımda aynı verilerin destekleneceği garanti edilmez.
- **OBD-II:** Canlı veri kapsamı aracın ECU'suna, protokolüne ve kullanılan OBD adaptörüne göre değişir.
- **Cihaz:** Telefonlarda ve Android araç multimedya ünitelerinde kullanım hedeflenir; performans donanıma göre değişebilir.

[LoganOS 4.22.38 tam kaynak ZIP](LoganOS_4.22.38_KAYNAK.zip) ana dalda bulunur. [Depo dosyalarını görüntüle](https://github.com/kuara17/LoganOS/tree/main).

## Güvenlik ve beta durumu

- Aracı kullanırken ekrana bakmayın ve uygulamayı yönetmeyin; dikkatinizi yoldan ayırmayın.
- OBD-II değerleri bilgilendirme amaçlıdır; profesyonel arıza tespitinin veya fiziksel kontrolün yerine geçmez.
- Beta yazılım hatalar içerebilir. Uygulamayı güvenlik açısından kritik araç sistemleri için tek bilgi kaynağı olarak kullanmayın.
- Yalnızca üreticisinin talimatlarına uygun OBD adaptörleri kullanın.

## English

**An OEM-inspired Android digital cockpit project for Renault and Dacia vehicles.**

LoganOS brings supported OBD-II vehicle data, trip-computer functions, optional maintenance tracking and multiple cockpit layouts into an in-car interface.

[**Download the latest beta APK**](https://kuara17.github.io/LoganOS/download.html) · [Release notes](https://github.com/kuara17/LoganOS/releases) · [GitHub repository](https://github.com/kuara17/LoganOS)

> **Release channel:** Beta — active development. The download link automatically resolves the newest published APK, including prereleases; it is not pinned to an older version.

### Features

- **Digital cockpit:** In-vehicle interface inspired by Renault/Dacia design language.
- **Multiple cockpit layouts:** Classic Cluster, Standard Digital Motion, Modern Digital Motion and Premium Drive.
- **OBD-II vehicle data:** Live parameters supported by the vehicle ECU, protocol and adapter.
- **Trip computer:** Driving and journey information.
- **Maintenance and service:** Optional maintenance items, editable distance/time intervals and service history.
- **Separate navigation view:** Open navigation when needed without permanently occupying the main cockpit.

### Navigation approach

Navigation is intended to open in a separate view without permanently occupying the main cockpit. Premium Drive offers two selectable navigation layouts, focused on either the vehicle scene or music. The local DEMO map uses illustrative streets and route guidance. Actual navigation behavior depends on the selected source and device permissions.

### Compatibility

- **Android:** Minimum Android 8.0 (API 26).
- **Vehicles:** Renault and Dacia models are the primary target. Identical data support is not guaranteed across all models, engines, ECUs or hardware.
- **OBD-II:** Live-data availability depends on the vehicle ECU, protocol and adapter.
- **Devices:** Designed for phones and Android in-car head units; performance varies by hardware.

The [LoganOS 4.22.38 complete source ZIP](LoganOS_4.22.38_KAYNAK.zip) is available on the main branch. [Browse repository files](https://github.com/kuara17/LoganOS/tree/main).

### Safety and beta status

- Never operate the app or inspect the screen while driving.
- OBD-II readings are informational and do not replace professional diagnosis or physical inspection.
- Beta software may contain defects. Do not rely on it as the sole source of safety-critical vehicle information.
- Use OBD adapters according to their manufacturer's instructions.