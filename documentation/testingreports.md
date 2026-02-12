# Raport de Testare
AI Shooter 2D — Team 8togo
 
## 1. Prezentare generala
 
Acest document descrie procesul de testare al aplicatiei AI Shooter 2D. Testarea a avut ca scop verificarea functionarii corecte a aplicatiei ca sistem complet, cu accent pe integrarea dintre backend, engine-ul de joc, comunicarea realtime si interfata grafica.
 
Scopul principal a fost validarea comportamentului aplicatiei in scenarii reale de utilizare, nu testarea izolata a componentelor.
 
---
 
## 2. Mediul de testare
 
- Backend: Python + Flask
- Frontend: React
- Engine: simulare pe baza de tick-uri
- Comunicatie: REST si WebSocket
- Test runner: pytest
- Testele au fost rulate din radacina proiectului
 
---
 
## 3. Strategia de testare
 
Testarea a fost facuta in principal end to end, urmarind fluxul complet al aplicatiei:
- initializarea jocului
- rularea simularii
- interactiunea prin API si WebSocket
- finalizarea rundelor
- generarea replay-urilor si a statisticilor
 
Accentul a fost pus pe verificarea integrarii dintre componente si pe corectitudinea starii jocului pe tot parcursul rularii.
 
Testarea unitara stricta a fost limitata, fiind preferata validarea functionarii complete a sistemului.
 
---
 
## 4. Testare automatizata
 
Testele automatizate au simulat scenarii reale de joc, folosind engine-ul real si interfata aplicatiei, fara mock-uri extensive.
 
### 4.1 Engine si mecanici de joc
 
Au fost testate urmatoarele:
- rularea determinista a jocului cu acelasi seed
- coliziuni intre proiectile, agenti si obstacole
- distrugerea obstacolelor
- respawn corect pentru modurile KOTH si CTF
- respectarea limitelor hartii
- regulile de terminare pentru modul Survival
- capturarea steagului si resetarea rundei in CTF
 
Rezultat:  
Mecanicile de joc functioneaza corect in toate scenariile testate.
 
---
 
### 4.2 API REST
 
Testarea API-ului a inclus:
- verificarea comportamentului atunci cand engine-ul nu este initializat
- pornirea si oprirea jocului
- salvarea automata a replay-urilor
- accesarea istoricului de replay-uri
- limitarea numarului maxim de replay-uri salvate
 
Rezultat:  
Endpoint-urile REST raspund corect si returneaza date consistente.
 
---
 
### 4.3 Comunicatie WebSocket
 
Au fost testate:
- conectarea clientului la server
- trimiterea starii initiale a jocului
- controlul simularii prin actiuni (step, request_state)
- tratarea actiunilor invalide
- sincronizarea corecta a tick-urilor
 
Rezultat:  
Comunicarea in timp real este stabila si corecta.
 
---
 
### 4.4 Statistici si rapoarte
 
Testarea a verificat:
- generarea rapoartelor de statistici la final de runda
- prezenta indicatorilor principali (kills, deaths, damage, DPS, KDA)
- comportamentul sistemului in lipsa datelor suficiente
 
Rezultat:  
Rapoartele de statistici sunt generate corect, fara erori.
 
---
 
## 5. Testare manuala
 
Aplicatia a fost testata manual pe parcursul dezvoltarii, in special in timpul sesiunilor de gameplay.
 
Testarea manuala a inclus:
- rularea tuturor modurilor de joc
- testarea cu mai multi agenti simultan
- verificarea afisarii corecte in interfata grafica
- testarea sistemului de replay (play, pause, frame-by-frame)
- verificarea statisticilor afisate in frontend
 
Problemele identificate au fost inregistrate si remediate progresiv.
 
---
 
## 6. Stabilitate si performanta
 
Testarea cu un numar mai mare de agenti a evidentiat:
- stabilitate buna a engine-ului
- posibile limitari de performanta la scenarii incarcate
- necesitatea optimizarii mesajelor si a deciziilor AI
 
Au fost aplicate optimizari pentru imbunatatirea comportamentului si reducerea incarcarilor inutile.
 
---
 
## 7. Concluzie
 
Testarea end to end a confirmat ca aplicatia functioneaza corect ca sistem integrat.  
Toate functionalitatile cerute au fost implementate si validate, iar aplicatia este stabila si pregatita pentru evaluare si livrare finala.