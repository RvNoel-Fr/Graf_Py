# Guide d'utilisation — Graf_Py

Ce guide décrit pas à pas l'utilisation de **Graf_Py**, l'application de visualisation, d'analyse et d'export haute résolution de courbes issues de fichiers CSV multi-voies.

---

## Sommaire

1. [Lancer l'application et charger un fichier CSV](#1-lancer-lapplication-et-charger-un-fichier-csv)
2. [Configurer l'axe des abscisses (X) et le pas de temps](#2-configurer-laxe-des-abscisses-x-et-le-pas-de-temps)
3. [Sélectionner les voies, couleurs, unités et multi-axes Y](#3-sélectionner-les-voies-couleurs-unités-et-multi-axes-y)
4. [Personnaliser la présentation du graphique](#4-personnaliser-la-présentation-du-graphique)
5. [Navigation, zoom, sélection de courbes et légende](#5-navigation-zoom-sélection-de-courbes-et-légende)
6. [Analyse sur intervalle (moyenne, min, max, pente, R²)](#6-analyse-sur-intervalle-moyenne-min-max-pente-r)
7. [Courbes de tendance et constante de temps τ (1er ordre)](#7-courbes-de-tendance-et-constante-de-temps-τ-1er-ordre)
8. [Annotations graphiques (flèches, repères, textes)](#8-annotations-graphiques-flèches-repères-textes)
9. [Statistiques descriptives des voies](#9-statistiques-descriptives-des-voies)
10. [Exporter un graphique haute résolution (PNG, JPG, SVG)](#10-exporter-un-graphique-haute-résolution-png-jpg-svg)
11. [Récapitulatif des raccourcis souris et clavier](#11-récapitulatif-des-raccourcis-souris-et-clavier)

---

## 1. Lancer l'application et charger un fichier CSV

### Lancement
- **Version exécutable portable (Windows, sans Python)** : décompressez `Graf_Py_v1.3_Windows.zip` et double-cliquez sur **`Graf_Py.exe`** (conservez le dossier `_internal` à côté).
- **Depuis les sources** : double-cliquez sur `Lancer_Graf_Py.bat`, ou exécutez :
  ```powershell
  D:\Antigravity\Graf_Py\.venv\Scripts\python.exe D:\Antigravity\Graf_Py\main.py
  ```
  Vous pouvez aussi passer un fichier CSV directement en argument.

### Ouvrir un fichier CSV
- Cliquez sur **`Ouvrir un CSV...`** dans la barre supérieure, **ou**
- **Glissez-déposez** votre fichier `.csv` directement sur la fenêtre de l'application.

### Détection automatique du format
Graf_Py détecte automatiquement :
- l'**encodage** (`UTF-8`, `UTF-8 BOM`, `Windows-1252`, `Latin-1`),
- le **séparateur de colonnes** (`;`, `,`, tabulation, `|`),
- le **séparateur décimal** (`.` ou `,`).

Si un fichier particulier est mal reconnu, vous pouvez forcer manuellement **`Séparateur`** et **`Décimale`** dans la carte **Source CSV & Axe des abscisses** (le fichier est rechargé immédiatement).

---

## 2. Configurer l'axe des abscisses (X) et le pas de temps

Dans la carte **Source CSV & Axe des abscisses** (en haut à gauche) :
- **`Axe X`** : choisissez la colonne servant d'abscisse (temps, date/heure, ou `Index d'échantillon (0, 1, 2...)`).
- **Détection automatique du pas de temps `(1 pdt=xx s)`** :
  - Si la 1re colonne contient une indication de pas de temps (ex. `Temps (1 pdt=5 s)` ou `pdt=0.5 min`), elle est automatiquement exclue des courbes Y et son intervalle est renseigné dans le champ **`1 pdt`**.
  - Vous pouvez ajuster manuellement la valeur **`1 pdt`** en secondes.
- **`Tracer X en heures : Temps (heure)`** : cochez cette case pour convertir automatiquement l'axe des abscisses en heures avec le libellé `Temps (heure)`.

---

## 3. Sélectionner les voies, couleurs, unités et multi-axes Y

Le tableau **`Voies détectées (colonnes)`** recense toutes les entêtes du fichier CSV :

| Colonne | Rôle |
| --- | --- |
| **`✓`** | Cochez / décochez la voie à tracer sur le graphique. |
| **`Col`** | Pastille de couleur de la courbe : **cliquez** dessus pour choisir une couleur personnalisée. |
| **`Nom de la voie`** | Nom issu de l'entête du CSV. **Double-cliquez** pour renommer son affichage sur le graphique (légende, tendances, statistiques ; laisser vide restaure le nom d'origine). |
| **`Unité`** | Unité extraite automatiquement (ex. `°C`, `bar`, `L/min`, `W`). **Double-cliquez** pour la modifier manuellement. |
| **`Axe`** | Axe vertical attribué (`y1`, `y2`, `y3`, …). Modifiable voie par voie via le menu déroulant. |
| **`Plage`** | Aperçu rapide `min .. max` des valeurs de la voie. |

### Outils rapides
- **Champ `Filtrer les voies...`** : filtre instantanément la liste par mot-clé (pratique pour les fichiers de 30+ voies).
- **`Tout` / `Aucun` / `Inverser`** : coche, décoche ou inverse toutes les voies actuellement visibles (après filtrage).
- **`Auto-axes`** : regroupe automatiquement les voies par unité sur des axes dédiés (`y1`, `y2`, `y3`, …), harmonise les familles de couleurs et **réinitialise l'échelle de tous les axes (X et Y)**.

---

## 4. Personnaliser la présentation du graphique

Dans la carte **`Présentation du graphique`** (en bas à gauche) :
- **`Titre`**, **`Axe X`**, **`Axe Y`** : personnalisez les intitulés (laissés vides, ils sont générés automatiquement d'après le nom du fichier et les unités). Décochez la case **`Afficher`** à droite du champ `Titre` pour **ne pas afficher de titre** sur le graphique.
- **`Style`** :
  - *Clair Moderne* : fond clair doux, idéal pour les rapports et présentations ;
  - *Publication Scientifique* : cadre complet épuré, fond blanc pur, **tous les axes Y tracés en gris foncé** et **libellés d'axes automatiquement traduits en anglais** (`Temperature`, `Pressure`, `Flow rate`, `Power`, `Time (s)` / `Time (h)`, …) ;
  - *Sombre Élégant* : contraste élevé sur fond foncé.
- **`Tracé`** : choisissez `Lignes`, `Points` ou `Lignes + Points`, et réglez l'épaisseur du trait (par défaut **`1.0 px`**).
- **Multi-axes compactés** : dès qu'au moins 3 axes Y sont affichés (`y1`, `y2`, `y3`, `y4`…), les espacements et tailles sont automatiquement compactés pour maximiser la surface utile du graphique.
- **`Grille` / `Légende`** : activez ou masquez la grille (majeure + mineure) et la légende.
- **`Mode sombre` / `Mode clair`** (en haut à droite) : bascule le thème visuel de toute l'interface.

> **Conservation du zoom** : modifier le titre, les libellés, le style, le mode de tracé, l'épaisseur, la grille ou la légende **ne réinitialise jamais votre zoom ni vos bornes d'axes**.

---

## 5. Navigation, zoom, sélection de courbes et légende

### Barre d'outils Matplotlib (au-dessus du graphique)
- **Maison (`Home`)** : réinitialise **X et tous les axes Y (`y1`, `y2`, `y3`…)** sur les bornes complètes des données.
- **Flèches `Précédent` / `Suivant`** : navigue dans l'historique des zooms.
- **Croix (`Pan`)** : déplace le graphique par cliquer-glisser (clic droit + glisser pour étirer les axes).
- **Loupe (`Zoom`)** : tracez un rectangle à la souris pour zoomer sur une zone précise.

### Interactions directes sur les courbes
- **Survol d'une courbe** : le curseur devient une main et la barre d'état en bas affiche en direct **`X`**, **l'axe et la valeur `Y` propres à la voie survolée** (ex. `Y2 = 1.45 bar`, `Y3 = 12.6 L/min`) ainsi que `• Voie : <Nom de la voie>`. En dehors d'une courbe, l'affichage revient sur `Y1`.
- **Clic gauche sur une courbe** : met la courbe en évidence (halo + trait renforcé) et sélectionne automatiquement sa ligne dans le tableau de gauche (`Échap` ou clic dans le vide pour désélectionner).
- **Clic droit sur une courbe** : ouvre un menu contextuel affichant :
  - le nom de la voie, son axe et la valeur Y locale ;
  - **`Changer la couleur de cette voie...`** ;
  - **`Masquer cette courbe`** ;
  - le sous-menu **`Courbe de tendance ▸`** (accès en un clic).

### Interactions sur les axes verticaux (`y1`, `y2`, `y3`…)
- **Clic droit sur un axe vertical** (trait d'axe, graduations ou titre Y) : ouvre un menu dédié permettant de personnaliser :
  - **`Police des axes`** (polices courantes ou sélecteur système complet) ;
  - **`Taille des titres d'axes`** (`Auto`, `8` à `16 pt` ou taille personnalisée) ;
  - **`Taille des valeurs (graduations)`** (`Auto`, `7` à `14 pt` ou taille personnalisée) ;
  - **`Réinitialiser la police et les tailles`**.
- Ces réglages s'appliquent immédiatement à **l'ensemble des axes** tout en **conservant les couleurs propres à chaque axe** et sans réinitialiser le zoom.

### Interactions sur la légende
- **Déplacement libre** : cliquez-glissez la légende n'importe où sur le graphique.
- **Clic droit sur la légende** : ouvre le menu dédié permettant de :
  - placer la légende automatiquement ou à l'extérieur (*Au-dessus*, *En dessous*, *À droite*) ;
  - changer la taille et la couleur de la police ;
  - masquer / afficher la légende.

---

## 6. Analyse sur intervalle (moyenne, min, max, pente, R²)

Pour analyser une portion temporelle précise (rampe, palier, essai) :
1. Maintenez **`Ctrl + clic gauche + glisser`** sur le graphique (ou activez le bouton **`Sélection intervalle (Ctrl+Glisser)`** dans la barre du graphique).
2. La zone est surlignée et la fenêtre non modale **`Résultats intervalle`** s'ouvre automatiquement avec, pour chaque courbe cochée :
   - **Moyenne**, **Min**, **Max**, **Pente** (régression linéaire sur l'intervalle) et **$R^2$**, ainsi que le nombre de points.
3. Cliquez sur **`Copier dans le presse-papiers`** : le tableau est copié avec le séparateur `;` et la décimale adaptée au CSV, prêt à être collé directement dans **Excel** ou **LibreOffice Calc**.
4. **Conserver plusieurs intervalles (multi-couleurs)** :
   - Cliquez sur **`Conserver ce tracé`** (fond bleu transparent par défaut pour le 1er) afin de le laisser affiché sur le graphique ; le prochain **`Ctrl + Glisser`** tracera automatiquement un nouvel intervalle d'une autre couleur (vert, ambre, violet, rose, cyan…).
   - Vous pouvez aussi cocher **`Conserver automatiquement les intervalles`** pour enchaîner plusieurs sélections `Ctrl + Glisser` de couleurs différentes sans clic supplémentaire.
5. Utilisez **`Résultats intervalle`** pour réouvrir la fenêtre ou **`Effacer intervalle`** / **`Effacer les intervalles`** pour tout effacer.

---

## 7. Courbes de tendance et constante de temps $\tau$ (1er ordre)

### Accès
- Cliquez sur le bouton **`Tendances`** (barre au-dessus du graphique) pour ouvrir la fenêtre non modale **`Courbes de tendance — Équations & R²`**, **ou**
- Faites un **clic droit directement sur une courbe** puis choisissez **`Courbe de tendance ▸`**.

### Modèles disponibles
1. **Linéaire** : $y = a \cdot x + b$
2. **Polynomiale** : degré réglable de **2 à 6** ($y = a_n x^n + \dots + a_1 x + a_0$)
3. **Exponentielle** : $y = a \cdot e^{b x}$ (nécessite $Y > 0$)
4. **Constante de temps $\tau$ (1er ordre capacitif)** :
   $$y(t) = y_\infty + (y_0 - y_\infty) \cdot e^{-\frac{t - t_0}{\tau}}$$
   - Fonctionne en **montée / charge** comme en **descente / décharge**, même si le régime permanent n'est pas encore atteint.
   - Calcule et affiche **$\tau$** (temps à 63,2 %), **$3\tau$** (temps de réponse à 95 %), l'équation complète et **$R^2$**.
   - Place un **marqueur losange `τ (63%)`** directement sur la courbe et affiche une légende synthétique **`<Nom de la voie> [τ(63.2%)=xx s]`**.
5. **Moyenne mobile** : lissage centré sur une fenêtre réglable de **2 à 500 points**.

### Portée du calcul
Choisissez sur quelles données ajuster la tendance :
- **`Courbe complète`** : ensemble des points de la voie ;
- **`Zone zoomée visible`** : uniquement la plage actuellement affichée à l'écran (idéal après un zoom à la loupe sur une rampe ou un échelon thermique) ;
- **`Intervalle sélectionné`** : uniquement la plage délimitée par `Ctrl + Glisser`.

> Au clic droit sur une courbe, si le graphique est déjà zoomé (ou qu'un intervalle est actif), Graf_Py propose automatiquement la portée **`(zone zoomée)`** (ou `(intervalle)`).

### Affichage et export des résultats
- Chaque tendance est tracée sur le bon axe Y, au premier plan, avec un contour contrasté.
- L'équation et le $R^2$ apparaissent dans la **légende**, dans le **tableau de la fenêtre `Tendances`** et dans un **encadré sur le graphique** (activable via la case `Afficher l'encadré Équation & R² sur le graphique`).
- Le bouton **`Copier (tableur ;)`** copie le tableau récapitulatif des équations et $R^2$ pour Excel / Calc.

---

## 8. Annotations graphiques (flèches, repères, textes)

Faites un **clic droit sur le graphique** (en dehors de la légende) pour ajouter des repères :
- **`Tracer une flèche (à la souris)...`** : cliquez et glissez du point de départ vers la pointe (ou cliquez deux fois).
- **`Tracer une ligne verticale...`** : repère à une abscisse $X$ donnée (avec couleur, style de trait et libellé optionnel).
- **`Tracer une ligne horizontale...`** : repère à une ordonnée $Y$ sur l'axe choisi (`y1`, `y2`, …).
- **`Ajouter une zone de texte...`** : étiquette libre positionnée sur le graphique, avec option **`Entourage (cadre)`** activable/désactivable à la création ou ensuite au clic droit sur le texte sélectionné.

### Manipuler les annotations
- **Sélectionner / déplacer** : cliquez sur une annotation puis glissez-la à la souris (les flèches disposent de poignées sur le départ, la pointe et le corps).
- **Recolorer / supprimer** : clic droit sur l'annotation sélectionnée, ou touche **`Suppr`** pour la supprimer.
- **`Échap`** : désélectionne l'élément actif ou annule le tracé d'une flèche en cours.

---

## 9. Statistiques descriptives des voies

L'onglet **`Statistiques des voies`** regroupe deux tableaux mis à jour en temps réel :
1. **Statistiques descriptives globales** (sur l'ensemble de chaque voie cochée) :
   - `Points`, `Minimum`, `Maximum`, `Moyenne`, `Médiane`, `Écart-type` et quartiles `Q25 / Q75`.
2. **Statistiques par intervalle sélectionné (avec code couleur)** :
   - Affiche tous les intervalles conservés ainsi que l'intervalle actif, chacun identifié par sa **pastille de couleur** (`#1 Bleu`, `#2 Vert`, `#3 Ambre`, …), sa plage `[X_début - X_fin]`, la `Voie`, le nombre de `Points`, `Moyenne`, `Min`, `Max`, `Pente` et `R²`.
   - Le bouton **`Copier tous les intervalles (tableur ;)`** copie l'ensemble des jeux de valeurs (avec leur couleur) prêt à coller dans Excel / LibreOffice Calc.

---

## 10. Exporter un graphique haute résolution (PNG, JPG, SVG)

Dans la barre supérieure (à droite) :
1. Choisissez la résolution souhaitée dans **`DPI`** (`150`, `300`, `600`, `1200 DPI`).
2. Cliquez sur :
   - **`PNG`** : image sans perte haute résolution (recommandé pour Word / rapports) ;
   - **`JPG`** : image compressée haute qualité (qualité 96) ;
   - **`SVG`** : format vectoriel pur (polices conservées éditables dans Inkscape / Illustrator).

L'export reproduit exactement la vue courante (zooms, multi-axes, légende déplacée, tendances, encadré d'équations et annotations).

---

## 11. Récapitulatif des raccourcis souris et clavier

| Action | Raccourci |
| --- | --- |
| Sélectionner un intervalle d'analyse | **`Ctrl + clic gauche + glisser`** |
| Sélectionner une courbe / une annotation | **Clic gauche** sur l'élément |
| Déplacer la légende ou une annotation | **Clic gauche + glisser** sur l'élément |
| Menu de la légende | **Clic droit** sur la légende |
| Menu des axes (police et taille des titres & valeurs) | **Clic droit** sur un axe vertical (`y1`, `y2`…) |
| Menu de courbe (couleur, masquer, tendance) | **Clic droit** sur une courbe |
| Menu d'annotations (flèche, lignes V/H, texte) | **Clic droit** sur le graphique (hors légende) |
| Supprimer l'annotation sélectionnée | **`Suppr`** (`Delete`) |
| Désélectionner / annuler le mode flèche | **`Échap`** (`Esc`) |
| Renommer l'affichage d'une voie | **Double-clic** dans la colonne `Nom de la voie` |
| Modifier l'unité d'une voie | **Double-clic** dans la colonne `Unité` |
| Ouvrir rapidement un CSV | **Glisser-déposer** le fichier sur la fenêtre |
