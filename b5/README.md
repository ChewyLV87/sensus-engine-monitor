# XC90 B5 · 0.30.0 · IHU 3.2

Auto stāv. Atver Settings → B5 Test. 30 sekundes. Nofotografē visu ekrānu pēc STOPPED. Ja A54 ir pievienots, OBD rādījumi turpina mainīties līdz A54 sesijas beigām. Vari testēt arī bez A54.

- NDeviceLib pārbauda tikai divu eksportu pieejamību jau ielādētā bibliotēkā. NOT LOADED var nozīmēt arī nepieejamu moduļa meklēšanu. Netiek uzstādīts koplietots notikumu apstrādātājs.
- APS eļļas sensora konfigurācijas un patēriņa spoguļa rindas pārbauda funkciju nosaukumus. FOUND neapstiprina konkrētu mērījumu.
- Qt events ir infoUpdated skaits. Current un Avg ir APS neapstrādātās vērtības. Zero pairs skaita vienlaicīgas nulles. Unit un Type ir lokāli APS kodi bez pieņemtas mērvienības.
- Apakšējās sešas vērtības saņem tikai no A54 0.29. Bez tā paliek svītras. A54 APK nav jāpārinstalē.
- Jaunais tests nelasa fizisko atmiņu, nesūta pieprasījumus ECU un neabonē NSubCpu. Atsevišķi palaista A54 lietotne turpina savu OBD testu.

## Ziņojumu dati

[Enzo Amorim tabula](https://github.com/Enzo-Amorim/sensus-apps/blob/main/docs/ihu32-messages.csv) un [pengee apraksts](https://github.com/pengee/sensus-ihu-architecture/blob/main/docs/vehicle-data.md). ID atbilstība konkrētā B5 lokālajiem notikumiem nav pārbaudīta. decode.py ir atsevišķs datora rīks zināmiem viena baita ierakstiem. Nav pievienots tiešraides avotam. Nelieto AF80 kopā ar AF81 summēšanai. B096 nav apstiprināts atlikums litros. AF8B nav mm.
