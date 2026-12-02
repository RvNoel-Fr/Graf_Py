# Graf_Py — Visualiseur & Analyseur de Courbes CSV

Application Python avec interface graphique (**PySide6** + **Matplotlib**) dédiée à la lecture, la visualisation multi-axes, l'annotation interactive, les courbes de tendance (dont constante de temps $\tau$) et l'export haute résolution de fichiers CSV multi-voies (jusqu'à 30+ colonnes).

> **Manuel utilisateur complet** : consultez [GUIDE_UTILISATION.md](GUIDE_UTILISATION.md) pour la prise en main pas à pas, le détail de chaque outil et le tableau des raccourcis souris/clavier.

---

## Environnement et lancement

- **Environnement virtuel** : `D:\Antigravity\Graf_Py\.venv` (Python 3.11)
- **Dépendances** (`requirements.txt`) : `PySide6`, `matplotlib`, `numpy`, `pandas`, `scipy`, `pillow`

### Lancer l'application
- Double-cliquer sur `Lancer_Graf_Py.bat`, ou exécuter :
```powershell
D:\Antigravity\Graf_Py\.venv\Scripts\python.exe D:\Antigravity\Graf_Py\main.py
```
Il est possible de passer un fichier CSV en argument (ex. `exemple_mesures.csv`) ou de glisser-déposer un fichier directement sur la fenêtre.

### Exécuter les tests
```powershell
D:\Antigravity\Graf_Py\.venv\Scripts\python.exe D:\Antigravity\Graf_Py\test_graf_py.py
```
(14 tests unitaires et GUI sans affichage couvrant le chargement CSV, les unités/axes, les exports, les sélections d'intervalle, la légende, les annotations, la préservation des axes et les courbes de tendance.)

---

## Architecture des fichiers

| Fichier | Rôle |
| --- | --- |
| `main.py` | Point d'entrée de l'application Qt (`MainWindow`). |
| `ui_main.py` | Interface principale (`MainWindow`), tableau des voies, menus contextuels, pop-up d'intervalle (`IntervalResultsDialog`) et gestion des interactions souris/clavier. |
| `csv_loader.py` | Détection automatique d'encodage, séparateur (`;`, `,`, `\t`, `\|`) et décimale (`.` / `,`), extraction des unités et pas de temps `(1 pdt=xx s)`, affectation automatique des axes et tons de couleurs. |
| `plot_engine.py` | Moteur Matplotlib (`PlotEngine`), rendu mono/multi-axes (`y1`, `y2`, `y3`…), mise à jour sur place (`update_presentation`, `update_legend`, `update_annotations`, `update_curve_highlight`) et exports PNG/JPG/SVG. |
| `analysis.py` | Statistiques descriptives (`compute_descriptive_stats`), calculs sur intervalle (`compute_interval_stats` : moyenne, min, max, pente, $R^2$), courbes de tendance (`compute_trendline` : linéaire, polynomiale, exponentielle, moyenne mobile) et formatage tableur `;`. |
| `styles.py` | Feuilles de style QSS claire (`LIGHT_QSS`) et sombre (`DARK_QSS`). |
| `exemple_mesures.csv` | Jeu de données d'exemple multi-voies (`;` et décimale `,`). |
| `GUIDE_UTILISATION.md` | Manuel d'utilisation pas à pas (fonctionnalités, tendances, constante de temps $\tau$, raccourcis). |
| `test_graf_py.py` | Suite de 15 tests automatisés (`unittest`). |

---

## Fonctionnalités implémentées

### 1. Lecture CSV & tableau de sélection des voies
- Récupération automatique des entêtes de colonnes dans un tableau à cases à cocher avec recherche/filtre et boutons `Tout`, `Aucun`, `Inverser`.
- Répartition des largeurs de colonnes pour laisser un maximum d'espace aux noms de voies (`✓`, `Col`, `Nom de la voie` extensible, `Unité`, `Axe`, `Plage`).
- **Pas de temps `(1 pdt=xx s)`** : si la 1re colonne contient `(1 pdt=xx s)` (ou `min`, `ms`, `h`), elle est exclue du tracé Y, son intervalle est extrait dans le champ `1 pdt` et la case **`Tracer X en heures : Temps (heure)`** permet de tracer les abscisses en heures avec le libellé `Temps (heure)`.

### 2. Multi-axes Y automatiques & couleurs coordonnées
- Extraction automatique de l'unité en fin d'entête (ex. `Elément Chauffant 1 (°C)` → `°C`) et regroupement automatique par axe (`y1`, `y2`, `y3`…), modifiable voie par voie ou via `Auto-axes`.
- Libellés d'axes par grandeur physique (`°C` → `Température (°C)`, `bar` → `Pression (bar)`, `L/min` / `l/min.` → `Débit (...)`, `W` → `Puissance (W)`).
- Couleurs des courbes assorties à la famille de couleur de leur axe avec variation déterministe de tons lorsqu'une même unité/axe regroupe plusieurs courbes.

### 3. Interactions sur le graphique (avec conservation du zoom/axes)
- **Sélection d'intervalle (`Ctrl + clic gauche + glisser` ou bouton `Sélection intervalle`)** :
  - Surligne la plage sur le graphique et ouvre une **pop-up non modale** affichant `Moyenne`, `Min`, `Max`, `Pente` et `R²` pour chaque courbe cochée.
  - Format tabulaire séparé par `;` avec le nombre de points après la plage horaire et décimale alignée sur le CSV, prêt à être copié dans le presse-papiers (`Copier dans le presse-papiers`) pour Excel / LibreOffice Calc.
- **Légende déplaçable** :
  - Déplaçable librement à la souris (glisser-déposer).
  - **Clic droit sur la légende uniquement** : menu contextuel pour déplacer la légende (y compris à l'extérieur : au-dessus, en dessous, à droite), changer la taille/couleur de police ou masquer/afficher.
- **Sélection des courbes** :
  - Survol d'une courbe : affiche son nom dans la barre d'état.
  - Clic gauche sur une courbe : la met en évidence sur le graphe et sélectionne sa ligne dans le tableau.
  - **Clic droit sur une courbe** : affiche le nom de la voie, son axe et des raccourcis (recolorer, masquer).
- **Annotations graphiques (clic droit sur le graphique hors légende)** :
  - **`Tracer une flèche (à la souris)...`** (glisser ou deux clics ; poignées départ/pointe et corps déplaçables).
  - **`Tracer une ligne verticale...`**, **`Tracer une ligne horizontale...`**, **`Ajouter une zone de texte...`**.
  - Tous ces éléments sont sélectionnables et déplaçables à la souris (`Suppr` pour supprimer la sélection, `Échap` pour désélectionner).
- **Préservation des axes** : modifier la présentation (titre, libellés, thème, style de tracé, épaisseur, grille, légende), sélectionner une courbe ou ajouter/déplacer des annotations ne réinitialise pas les bornes `xlim`/`ylim` modifiées.

### 4. Courbes de tendance (avec équation, constante de temps $\tau$ et $R^2$)
- Modèles disponibles : **Linéaire** ($y = a x + b$), **Polynomiale** (degré 2 à 6), **Exponentielle** ($y = a e^{b x}$, affinée par moindres carrés non linéaires), **Constante de temps $\tau$ (1er ordre capacitif)** ($y(t) = y_\infty + (y_0 - y_\infty) e^{-(t-t_0)/\tau}$, charge et décharge, avec calcul de $\tau$, $3\tau$ et repère visuel `τ (63%)` sur le graphe) et **Moyenne mobile** (fenêtre centrée de 2 à 500 points).
- Portée réglable : **Courbe complète**, **Zone zoomée visible** ou **Intervalle sélectionné**.
- Accès direct par **clic droit sur une courbe** (`Courbe de tendance ▸`) ou via le bouton **`Tendances`** (fenêtre non modale `TrendlinesDialog`).
- Tracé automatique sur le bon axe Y en mode multi-axes, sans réinitialiser le zoom/pan.
- Affichage de l'équation et du $R^2$ dans la légende, dans un encadré optionnel sur le graphique et dans un tableau copiable au format tableur (`;`), avec option de calcul sur la courbe complète ou uniquement sur l'intervalle sélectionné.

### 5. Exports haute qualité
- Boutons directs dans la barre supérieure : **PNG** (150 à 1200 DPI), **JPG** (qualité 96, 150 à 1200 DPI) et **SVG** vectoriel (`svg.fonttype = "none"`).

---

## Prochaines évolutions prévues
- Outils complémentaires de **calculs statistiques avancés** (dans l'onglet `Statistiques des voies` / `analysis.py`).
