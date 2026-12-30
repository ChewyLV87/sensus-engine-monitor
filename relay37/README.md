# Engine Monitor 0.37 · privāts testa žurnāls

Windows datorā izpako visu ZIP. Vajag Python 3.9+ un GitHub CLI (gh).
Ja trūkst, terminālī izpildi `winget install Python.Python.3.12` un `winget install GitHub.cli`, pēc tam atver jaunu termināli.

1. Datoru un Sensus pieslēdz vienam uzticamam privātam Wi-Fi tīklam. Var izmēģināt iPhone hotspot, ja klienti savā starpā redz cits citu. Lokālais HTTP nav šifrēts. Nelieto publiskā tīklā.
2. Palaid Start.cmd. Ja vajag, autorizē GitHub CLI pārlūkā. Pārbaudi kontu un ar y apstiprini atsevišķu privātu repozitoriju sensus-engine-logs. Ja tāds jau ir publisks, programma aptur darbu. Pirmās izveides laikā GitHub var atbildēt 404 par vēl neesošu repo.
3. Izvēlies datora Wi-Fi IPv4 adresi. Ja Windows prasa, atļauj lietotni tikai privātajā tīklā. Atstāj logu atvērtu. Sesija ilgst 15 minūtes vai 60 pieņemšanas, pēc 8 nepareiziem PIN tā beidzas. Ctrl+C aptur.
4. Stāvošā auto atver Engine Monitor iestatījumus → Logs. Ievadi datora IP un sešu ciparu PIN. Send now sūta pašreizējo buferi. Auto sūta uzreiz un pēc tam ik pēc 30 sekundēm piecas minūtes, ja ir jauni dati. Atgriezies ar Back un veic testus. Pēc kļūdas pārbaudi IP un PIN un palaid sūtīšanu vēlreiz.
5. GitHub OK nozīmē apstiprinātu failu sessions/ mapē. PC queued nozīmē, ka fails ir datorā, nākamajā palaišanas reizē programma mēģinās vēlreiz. Lokālās kopijas glabājas %USERPROFILE%/EngineMonitorLogs. Pēc sakaru pārtraukuma atkārtota nosūtīšana var radīt dublikātu.
6. Lai ChatGPT varētu nolasīt rezultātus, GitHub savienojumam piešķir piekļuvi privātajam repo un sarunā palūdz analizēt jaunākos žurnālus. Atslēgas un PIN sarunā nesūti.

Lietotne reizi sekundē saglabā līdz 120 pēdējiem paraugiem operatīvajā atmiņā. Tukšgaitā vienādi ieraksti tiek izlaisti. Aizverot lietotni, nenosūtītie dati pazūd. Minimizētā režīmā paraugu ievākšana apstājas. Dati ietver aktīvā avota skaitliskos rādījumus, kļūdu kodus, testu skaitītājus un pēdējās Qt metožu signatūras. Tā nav CAN ierakstīšana. ms ir relatīvais laiks, source 0 lokāls, 1 DoIP, 2 BT, 3 A54. Dažādi testi var atstāt iepriekšējās vērtības. Skaties arī stāvokļa kodus un paraugu skaitu. RAW 0 nav pierādījums derīgam mērījumam. Nav VIN, GPS, IP, PIN vai Bluetooth adreses lauku. Žurnāli var saturēt sensitīvus mērījumus. Saglabā repo privātu. Dzēšot failu GitHub, tā vēsture var saglabāties.
