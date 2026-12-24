

# Symbolsk Formelutleder

En Python 3-applikasjon med **moderne Tkinter GUI** og **innebygd LaTeX-rendring** som automatisk utleder formler fra gitte aksiomer og differensialrelasjoner ved hjelp av **ren symbolsk matematikk** (SymPy — ingen numerikk eller flyttall).


## Bilder

<img width="959" height="567" alt="image" src="https://github.com/user-attachments/assets/d80dba94-b8e7-4e61-9399-b9e606073738" />
<img width="959" height="566" alt="image" src="https://github.com/user-attachments/assets/92c12035-4281-4c03-a414-be8eb3741acc" />
<img width="959" height="548" alt="image" src="https://github.com/user-attachments/assets/a6e10ab5-512e-4144-906f-65f954fda002" />
<img width="959" height="564" alt="image" src="https://github.com/user-attachments/assets/a314d103-b06d-42a4-abea-6800c5caf710" />
<img width="959" height="561" alt="image" src="https://github.com/user-attachments/assets/7a2880b4-72e6-4370-9b97-6cd1d4205a62" />
<img width="953" height="560" alt="image" src="https://github.com/user-attachments/assets/2ab7d02a-f0b6-44c7-872a-d1338869b4bb" />


## Nytt i v2.1 (Moderne visning & brukervennlighet)

- **Lærebok-rendring av formler i sanntid:** Valgte formler tegnes med skarp STIX-matematikk (brøker, potenser, indekser, greske symboler, $\ln$, $e^{-t/(RC)}$, $\sqrt{\cdot}$) direkte i appen via Matplotlib `mathtext` — ingen ekstern LaTeX-installasjon kreves (med automatisk Unicode-fallback).
- **1-klikks variabelisolasjon:** Klikk rett på variabelpillene over formelkortet (f.eks. `[ W ]`, `[ m ]`, `[ v ]`, `[ v₀ ]`) for å løse og tegne formelen symbolsk for ønsket variabel umiddelbart.
- **Pen Unicode-visning i tabellen & inndata:** Tabellen viser lesbare formler (`v² = v₀² + 2·a·(x − x₀)`, `W = R·T·n·ln(V/V₀)`), og du kan også taste eller lime inn Unicode-symboler (`ω`, `λ`, `π`, `²`, `v₀`) rett i inndatafeltet.
- **Lys & Mørk modus + Zoom + Hurtiginnsetting:** Veksle mellom lyst og mørkt tema, zoom formelvisningen (`70 %–175 %`), bruk hurtigknapper for symboler/maler, og dobbelklikk i utledningsbeviset for å hoppe mellom formler.
- **Eksport:** Lagre hele formelsamlingen som en interaktiv, utskriftsklar **HTML-side (med MathJax)**, **Markdown/LaTeX**, ren tekst eller enkeltformler som høyoppløselig **PNG**.

## Støttede fagområder (77 verifiserte fysikklover)

1. **Mekanikk:** Kinematikk, dynamikk, energi, rotasjonsmekanikk, harmonisk oscillator, gravitasjon/Keplers 3. lov og trigonometrisk svingning.
2. **Elektromagnetisme:** Elektrostatikk, platekondensator, elektriske kretser, RC-utlading (separabel ODE + derivasjon til strøm), magnetisme, Faradays lov, spoleenergi og syklotron.
3. **Termodynamikk:** Ideell gass, isotermt arbeid & entropi (`ln(V/V₀)`), kinetisk gassteori (`v_rms`), adiabatisk prosess (`P·V^γ = P₀·V₀^γ`), varmekapasiteter og Carnot.
4. **Bølger & Optikk:** Bølgeligninger (`λ`, `ω`, `k`) og stående bølger på streng.
5. **Moderne fysikk:** Fotoner, de Broglie, spesiell relativitet og radioaktivt henfall med halveringstid.
6. **Fluidmekanikk:** Hydrostatisk trykk, kontinuitetsligningen, Arkimedes' lov og Bernoullis ligning.

## Installasjon og kjøring

```bash
pip install -r requirements.txt
```

Start moderne GUI:

```bash
python3 main.py
```

Kjør symbolsk test i terminalen:

```bash
python3 main.py --test
python3 main.py --test --category Elektromagnetisme
```

Kjør alle enhetstester (`unittest`):

```bash
python3 -m unittest discover -s tests -v
```
