# Engine Monitor 0.29 · Samsung A54

Eksperimentāls tests stāvošam XC90 B5 ar IHU 3.2 un vLinker FD+ (Bluetooth Classic, CAN 29/500). Android 12 vai jaunāks. Fiziskā automašīnā vēl nav pārbaudīts.

1. Uz A54 instalē šajā mapē esošo EngineMonitor-A54.apk. Tas ir testa APK ar atsevišķu testa parakstu. Ja vēlāk mainās paraksts, veco testa lietotni pirms atjauninājuma vajadzēs noņemt.
2. Sensus Homebrew izvēlies ChewyLV87/sensus-engine-monitor, zaru homebrew-test un Engine Monitor 0.29.0.
3. Ieslēdz ar paroli aizsargātu A54 mobilo tīklāju un pievieno Sensus tā Wi-Fi. Izmanto tikai uzticamu privātu tīklu. Lokālā HTTP datu plūsma nav šifrēta. Sesijas PIN ir īslaicīgs, nedalies ar to. Neatver portu internetā.
4. A54 atver Engine Monitor Bridge. Izvēlies tīklāja IPv4 adresi un spied Test Wi-Fi only. Ja tīklājs ieslēgts vēlāk, spied Refresh addresses. Ja adrešu ir vairākas, izmanto Sensus Wi-Fi tīkla vārtejas adresi, ja tā redzama.
5. Sensus atver Settings → Samsung A54 / Wi-Fi Bridge. Ieraksti IP adresi, pieskaries PIN laukam un ievadi sešus ciparus. Spied Connect. Gaidāms WI-FI OK, skaitītājiem Replies un Wi-Fi replies jāpieaug. Testa režīmā nav simulētu auto datu.
6. Spied Stop abās ierīcēs. Android Bluetooth iestatījumos savieno pārī vLinker FD-Android. Aizver citas OBD lietotnes un atvieno datora savienojumu. Ar ieslēgtu aizdedzi, automašīnai stāvot, spied Start vLinker FD+. Atļauj Nearby devices un pēc atļaujas spied Start vēlreiz.
7. Ievadi jauno PIN Sensus un spied Connect → Dashboard. Atstāj A54 lietotni priekšplānā. Apturi testu pirms braukšanas. Testa ilgums līdz 120 sekundēm. Pāriešana fonā aptur Android sesiju.

CHECK IP / PIN nozīmē, ka nav saņemta derīga atbilde. Pārbaudi tīklu, adresi, PIN un vai A54 sesija ir aktīva. Ja Wi-Fi pārbaude strādā, bet OBD tests apstājas, pieraksti kļūdu no A54. Tālrunis pieņem tikai lokālus rādījumu pieprasījumus. Sensus nevar nosūtīt OBD komandas. Pārbauda ātrumu katra cikla sākumā un pārtrauc testu, ja tas nav nulle vai nav saņemta atbilde. Atsevišķus mērījumus saglabā līdz 12 sekundēm. Lietotne nav paredzēta drošības brīdinājumiem.

## Build

Use JDK 21, Android platform 34 and Build Tools 34.0.0. Set ANDROID_HOME, KEYSTORE (absolute path to your own signing keystore) and STOREPASS. Run bash build.sh. The APK appears in out/. Decoder tests use Test.java with assertions enabled.
