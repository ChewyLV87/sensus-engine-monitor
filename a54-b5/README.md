# Engine Monitor B5 · 0.31.0

A54 (Android 12+) un Sensus IHU 3.2. Eksperimentāls tests stāvošam XC90 B5 ar vLinker FD+. Uz fiziska auto vēl nav pārbaudīts.

1. Sensus Homebrew zarā homebrew-test atjaunini Engine Monitor uz 0.31.0. Uz A54 instalē šīs mapes EngineMonitor-B5.apk. Tā ir atsevišķa testa lietotne ar jaunu parakstu. Veco Engine Monitor Bridge 0.29 aizver.
2. Savieno pārī vLinker FD-Android un aizver citas OBD lietotnes. Savieno Sensus ar privāto A54 Wi-Fi tīklāju. Izmanto tikai uzticamu tīklu, jo lokālais HTTP nav šifrēts.
3. Atver Engine Monitor B5 un izvēlies tīklāja IPv4 adresi. Test Wi-Fi only pārbauda tīklu. Uz Sensus izvēlies Settings → Samsung A54 / Wi-Fi Bridge un ievadi IP un PIN. Spied Connect un pārbaudi WI-FI OK.
4. Abās ierīcēs spied Stop. Ieslēdz aizdedzi. Spied Start vLinker FD+, atļauj Nearby devices un, ja nepieciešams, spied Start vēlreiz. Ievadi jauno PIN Sensus un spied Connect → Dashboard. Atstāj A54 lietotni priekšplānā. Apturi pirms braukšanas. Sesija ilgst līdz 120 s. Katrā ciklā pārbauda ātrumu, testa apturēšana nav momentāna.
5. Pieskaries lielajam ciparnīcas rādījumam, lai pārslēgtos uz PS un Nm. Pieskaries Turbo Boost joslai, lai redzētu 16 diagnostikas laukus. AdBlue un ATF Temp kartītes pārslēdz avotus. Svītra nozīmē, ka nav derīgu datu.

## Interpretācija

8G EST. izmanto TCM DA89 ar zīmi un soli 0,1 Nm. Transmisijas variants nav apstiprināts. PS ir aprēķins no šī momenta un ECM DA48 ar ne vairāk kā 600 ms starpību. DABC ir atsevišķs ECM aprēķins. DA3B un DA60 ir TCM temperatūras avoti. E431, E42F un E430 ir ECM dati litros pēc pārrēķina no ml. D981 un D982 ir eksperimentāli NRCM tiešie pieprasījumi. Atbildes adrese pieņemta pēc citu moduļu 29 bitu shēmas. Pēc diviem neveiksmīgiem cikliem NRCM pieprasījumi šajā sesijā beidzas. Lēnos AdBlue datus glabā līdz 30 s, pārējos līdz 12 s. Neizmanto testu drošības brīdinājumiem vai jaudas novērtēšanai kustībā.

## Build

JDK 21, Android platform and build tools 34. Set ANDROID_HOME, KEYSTORE (absolute path to your own signing keystore) and STOREPASS. Run bash build.sh. Test.java runs with assertions enabled. Optional CSV columns without a header are DA89 hex with 0x prefix, signed raw, paired RPM and gap in ms.
