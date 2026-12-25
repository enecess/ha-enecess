# Intégration enecess pour Home Assistant

[English](README.md) • [Deutsch](README.de.md) • [Polski](README.pl.md) • [中文](README.zh-CN.md) • [Italiano](README.it.md)

Ce dépôt fournit une intégration personnalisée pour **Home Assistant (HA)** destinée aux produits de la marque **enecess**.

> **Version requise de Home Assistant : 2025.12.5 ou ultérieure.**

## Appareils pris en charge

- **ecoMain** : connexion locale Modbus TCP (découverte automatique ou configuration manuelle) et cloud enecess.
- **ecoSolarMonitor** fonctionne uniquement en local. Ajoutez-le depuis la liste des sous-appareils de son ecoMain. L’exemple de [puissance optimisable](#solar-power) compare les puissances estimée, de référence et réelle.
- **ecoPlug** : uniquement via le cloud enecess. Sélectionnez plusieurs prises du même compte, puis modifiez la sélection dans **Configurer** si nécessaire.

Fonctions locales d’ecoMain selon le firmware :

- **136–138** : puissance active et énergie active directe/inverse.
- **139 ou ultérieur** : neuf types de mesures supplémentaires et réglage des phases dans **Configuration des canaux**.
- **140 ou ultérieur** : réglage des transformateurs de courant par canal et prise en charge d’ecoSolarMonitor et de ses réglages PV.

Les versions antérieures à 136 ne permettent pas de connexion locale ; utilisez les outils officiels pour les mettre à jour. Lorsqu’un ecoSub ou ecoSolarMonitor est hors ligne, ses capteurs deviennent indisponibles ; les autres appareils continuent à s’actualiser et vos sélections sont conservées. Rechargez l’intégration après une mise à jour du firmware.

---

## Installation

**Home Assistant 2026.11 ou ultérieur :** Dans **Settings → Marketplace → Browse**, trouvez **enecess**, choisissez **Install** et redémarrez si demandé ([guide officiel](https://www.home-assistant.io/integrations/marketplace/)).

> ![Home Assistant Marketplace: enecess under Available on the Browse tab](docs/images/ha-marketplace-search.jpg)

**Home Assistant 2026.10 ou antérieur :** Cette intégration figure dans la **liste des dépôts par défaut de HACS**. Recherchez directement **enecess** dans HACS pour l’installer.

### 1) Installer HACS (si ce n’est pas déjà fait)

Suivez le guide officiel d’utilisation de HACS :

- **Commencer avec HACS**
  [👉 Cliquer pour continuer](https://hacs.xyz/docs/use/)

### 2) Télécharger / installer l’intégration depuis HACS

1. Ouvrez **HACS** dans Home Assistant.
2. Recherchez **enecess** et ouvrez les détails de l’intégration.
3. Cliquez sur **Download**.
4. Une fois le téléchargement terminé, **redémarrez Home Assistant** :
    - Paramètres → Système → Redémarrer

> ![HACS: Search for the enecess integration](docs/images/hacs-integration-download-1.png)

---

> ![Home Assistant: Restart Home Assistant in the System menu](docs/images/ha-restart.jpg)

---

## Ajouter l’intégration dans Home Assistant

Choisissez une option dans **Action** ou **Action suivante**, puis validez le formulaire. Dans les menus ecoMain, validez **Terminer** pour appliquer les modifications.

Deux points d’entrée sont disponibles pour ecoMain :

### Méthode 1 : depuis « Découverts » (zeroconf / mDNS)

L’intégration prend en charge **zeroconf (mDNS)**. Lorsque ecoMain est sous tension et sur le même réseau que Home Assistant :

1. Ouvrez **Paramètres → Appareils et services**.
2. Repérez la carte **enecess / ecoMain** dans **Découverts**.
3. Sélectionnez **Ajouter** sur cette carte.
4. Vérifiez le numéro de série et l’adresse IP détectés, puis validez le formulaire.
5. Poursuivez avec les [étapes 3 à 5 de la configuration locale](#local-setup).

> ![Home Assistant: Open Devices & services](docs/images/ha-add-integration-1.jpg)

---

> ![Home Assistant: Discovered ecoMain card with Add](docs/images/ecomain-solar-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and IP address from the Discovered card](docs/images/ecomain-solar-local-confirm.jpg)

### Méthode 2 : depuis « Ajouter une intégration »

1. Ouvrez **Paramètres → Appareils et services → Ajouter une intégration**.
2. Recherchez **enecess**. Si Home Assistant affiche des appareils découverts, choisissez **Set up another instance of enecess** pour sélectionner vous-même le type d’appareil.
3. Choisissez le type d’appareil :
   - **ecoMain** : puis **Découverte automatique (local)**, **Configuration manuelle (local)** ou **Connexion au compte (cloud)**.
   - **ecoPlug** : accès direct à la connexion au compte cloud.

> ![Home Assistant: Search for enecess in Add Integration](docs/images/ha-add-integration-2.jpg)

---

> ![Home Assistant: Set up another instance of enecess](docs/images/ha-add-integration-3.jpg)

---

> ![enecess: Add Device with ecoMain selected](docs/images/select-device-type.jpg)

---

> ![ecoMain: Choose the local or cloud Add Method](docs/images/select-add-method.jpg)

---

## Configurer ecoMain

ecoMain propose **Découverte automatique (local)**, **Configuration manuelle (local)** et **Connexion au compte (cloud)**. La découverte automatique peut aussi démarrer depuis une carte ecoMain découverte.

<a id="local-setup"></a>

### A) Découverte automatique (local)

Pour ecoMain et Home Assistant sur le même réseau local autorisant mDNS :

1. Démarrez depuis **Ajouter une intégration → enecess → ecoMain → Découverte automatique (local)**, ou sélectionnez **Ajouter** sur la carte ecoMain découverte.
2. Si une liste apparaît, repérez votre ecoMain par son numéro de série et son adresse, puis validez **Continuer**. Vérifiez les informations dans **Confirmer l'appareil** et validez.
3. Dans **Configurer l'appareil**, sélectionnez les ecoSub ou **ecoSolarMonitor** en ligne que vous souhaitez ajouter. Dans **Intervalle d’interrogation Modbus**, choisissez **1, 5, 10, 30 ou 60 secondes** (**5 secondes** par défaut), puis sélectionnez **Continuer**. Vous pouvez régler l’intervalle même si aucun sous-appareil n’est en ligne.
4. Dans **Types de mesures**, sélectionnez au moins une mesure au total parmi les groupes **ecoSolarMonitor** (si sélectionné) et **ecoMain / ecoSub**, puis choisissez **Enregistrer**.
5. Configurez au besoin des **Entités supplémentaires**, par exemple pour inverser le signe de la puissance active, en prendre la valeur absolue ou calculer une somme ou une moyenne. Choisissez ensuite **Terminer**.

Si la liste est vide, validez **Réessayer** pour relancer la recherche. Vérifiez que les deux appareils utilisent le même sous-réseau ou VLAN et que le routeur autorise le multicast et mDNS. Vous pouvez aussi choisir **Configuration manuelle (local)**.

> ![ecoMain: Automatic Discovery with a discovered device selected](docs/images/ecomain-select-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and address after discovery or manual entry](docs/images/ecomain-local-confirm.jpg)

---

> ![Initial setup with ecoSub 1 and ecoSolarMonitor selected and a five-second polling interval](docs/images/ecomain-device-setup.jpg)

---

> ![ecoMain: Measurement Types with five ecoSolarMonitor measurement types selected by default](docs/images/ecomain-solar-measurements.jpg)

---

> ![ecoMain: Measurement Types with nine optional ecoSolarMonitor measurement types and a separate meter group](docs/images/ecomain-solar-measurements-daily.jpg)

---

> ![ecoMain: Extra Entities with Finish selected](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign ecoMain, ecoSub and ecoSolarMonitor to areas](docs/images/ecomain-solar-assign.jpg)

### B) Configuration manuelle (local)

Si la découverte automatique échoue, relevez l’**IP / le nom d’hôte** d’ecoMain dans le routeur ou les réglages de l’appareil, ainsi que le numéro de série sur son étiquette.

1. Choisissez **ecoMain → Configuration manuelle (local)**.
2. Renseignez **Numéro de série du maître** et **Adresse (IP ou nom d'hôte)**, puis confirmez les informations.
3. Suivez les [étapes 3 à 5 de la configuration locale](#local-setup) pour choisir les appareils, l’intervalle d’interrogation, les mesures et les éventuelles entités supplémentaires.

Home Assistant doit pouvoir atteindre l’adresse à travers le réseau et le pare-feu. Modbus TCP utilise le port **502**, sans saisie dans l’interface. En cas d’échec, vérifiez l’adresse, le câble réseau et les autorisations réseau.

> ![ecoMain: Select Manual Setup (Local)](docs/images/ecomain-manual-input-1.jpg)

---

> ![ecoMain: Manual Setup with serial number and address fields](docs/images/ecomain-manual-input-2.jpg)

### C) Connexion au compte (cloud)

Pour lire ecoMain via le **cloud enecess**, associez-le d’abord à votre compte dans l’**application officielle enecess (Android / iOS)**. Utilisez les mêmes identifiants ; l’intégration ne crée pas de compte.

1. Choisissez **ecoMain → Connexion au compte (cloud)** et renseignez **Nom d'utilisateur** et **Mot de passe** de l’application.
2. Choisissez votre appareil dans la liste **Maître ecoMain**. Dans **Confirmer l'appareil**, vérifiez le numéro de série, cochez les ecoSub souhaités et validez **Continuer**.
3. Dans **Types de mesures**, cochez au moins une mesure et choisissez **Enregistrer**. Configurez au besoin les **Entités supplémentaires**, puis validez **Terminer**.

Les données cloud s’actualisent environ toutes les **60 secondes**. L’intervalle d’interrogation Modbus local par défaut est de **5 secondes**.

> ![ecoMain: Select Account Login (Cloud)](docs/images/ecomain-cloud-login-1.jpg)

---

> ![ecoMain: Account Login with username and password fields](docs/images/ecomain-cloud-login-2.jpg)

---

> ![ecoMain: Select a device from the ecoMain Master dropdown](docs/images/ecomain-cloud-master-select.jpg)

---

> ![ecoMain: Confirm Device with cloud ecoSub selection](docs/images/ecomain-cloud-slaves-select.jpg)

---

> ![ecoMain: Measurement Types with cloud active energy and power selected](docs/images/ecomain-measurement-types-cloud.jpg)

---

> ![ecoMain: Extra Entities with Finish selected](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign cloud ecoMain and ecoSub to areas](docs/images/ecomain-cloud-accomplish.jpg)

---

## Configuration cloud et entités ecoPlug

ecoPlug prend uniquement en charge le **cloud enecess**, sans configuration locale ni entités supplémentaires.

1. Ouvrez **Paramètres → Appareils et services → Ajouter une intégration** et choisissez **enecess**. Si Home Assistant affiche des appareils découverts, choisissez **Set up another instance of enecess**.
2. Sous **Type d'appareil**, sélectionnez **ecoPlug** et validez.
3. Saisissez le nom d’utilisateur et le mot de passe de l’application enecess. Laissez **Continuer** sélectionné et validez.
4. Sous **Sélectionner les prises à ajouter**, cochez au moins une prise. Chaque ligne affiche le numéro de série et le nom de la prise, si elle en a un.
5. Choisissez **Enregistrer**, puis validez le formulaire. Home Assistant crée pour ce compte une entrée ecoPlug regroupant toutes les prises sélectionnées.
6. Pour modifier la sélection, ouvrez **Paramètres → Appareils et services → enecess** et choisissez **Configurer** à côté de l’entrée ecoPlug. Dans **Modifier ecoPlug → Sélectionner les prises à conserver**, gardez au moins une prise cochée. Choisissez **Enregistrer**, puis validez. Les prises décochées seront retirées de l’intégration.

> ![enecess: Add Device with ecoPlug selected](docs/images/ecoplug-select-device-type.jpg)

---

> ![ecoPlug: Account Login with username and password fields](docs/images/ecoplug-cloud-login.jpg)

---

> ![Desk lamp checked under Select Plugs to Add with Save selected](docs/images/ecoplug-select.jpg)

---

> ![Home Assistant: Name and assign ecoPlug to an area](docs/images/ecoplug-complete.jpg)

---

> ![ecoPlug: Open configuration from the integration entry](docs/images/ecoplug-options.jpg)

---

> ![Adjust ecoPlug with Desk lamp checked under Select Plugs to Keep](docs/images/ecoplug-selection-options.jpg)

Chaque prise sélectionnée fournit :

- Un **interrupteur** pour la commander via le cloud.
- `power_rt` : puissance active en **W**.
- `energy_total` : énergie active cumulée en **kWh**.

Actualisation environ toutes les **60 secondes**. Après une commande réussie, l’état demandé apparaît immédiatement ; les mises à jour cloud suivantes déterminent l’état courant.

> ![Desk lamp switched on with energy_total at 1.400 kWh and power_rt at 15.000 W](docs/images/ecoplug-entities.jpg)

---

## Configuration et options

### Modifier une entrée existante

Ouvrez **Paramètres → Appareils et services → enecess** et cliquez sur la roue dentée **Configurer** à côté de l’entrée.

> ![Home Assistant: Configure gear next to the local ecoMain entry](docs/images/ecomain-integration-entry.jpg)

- Pour ecoMain, vous pouvez modifier les ecoSub sélectionnés, les types de mesures et les entités supplémentaires. En local, les réglages d’installation et la prise en charge d’ecoSolarMonitor dépendent du firmware.
- Pour une entrée ecoMain locale, choisissez **1, 5, 10, 30 ou 60 secondes** dans **Configurer l'appareil → Intervalle d’interrogation Modbus**. Le champ affiche la valeur enregistrée ou **5 secondes** si aucun intervalle n’a été enregistré. Sous **Action suivante**, sélectionnez **Terminer** pour appliquer la modification.
- ecoPlug : prises sélectionnées.
- Pour changer de type d’appareil, utiliser un autre ecoMain ou passer de la connexion locale au cloud ou inversement, ajoutez une nouvelle entrée.

Pour ajouter ou modifier les types de mesures ecoSolarMonitor d’une entrée locale existante :

1. Dans **Configurer l'appareil → Sélectionner les modules esclaves à ajouter**, choisissez **ecoSolarMonitor** et les ecoSub souhaités, puis **Types de mesures**.
2. Sélectionnez au moins une mesure au total dans **ecoSolarMonitor** et **ecoMain / ecoSub**. Vous pouvez laisser l’un des groupes vide. Choisissez **Enregistrer** et validez.
3. Ouvrez au besoin **Configuration des canaux** ou **Configuration ecoSolarMonitor**. Revenez au menu et choisissez **Terminer**.

> ![Modbus polling interval options in seconds](docs/images/ecomain-polling-interval.jpg)

### Types de mesures

Choisissez les types de mesures après avoir ajouté les appareils. Pour les modifier, cliquez sur **Configurer**, sélectionnez **Types de mesures** sous **Action suivante**, puis validez.

- Les types de mesures pour **ecoSolarMonitor** et **ecoMain / ecoSub** se sélectionnent séparément. Gardez au moins un type de mesure au total ; vous pouvez sélectionner uniquement les types de mesures ecoSolarMonitor.
- Sélectionnez **Enregistrer** et validez. Poursuivez les autres réglages si nécessaire. Une fois les réglages terminés, choisissez **Terminer** et validez.
- Avant de désélectionner un appareil ou une mesure, modifiez les formules qui l’utilisent et retirez les autres entités supplémentaires qui en dépendent.
- Avant de décocher ecoSolarMonitor ou l’une des deux mesures de puissance, réglez la [puissance optimisable](#solar-power) sur **Désactivé** et enregistrez. Si seules des mesures solaires sont sélectionnées, activez et enregistrez au moins une mesure **ecoMain / ecoSub** avant de décocher ecoSolarMonitor.
- L’invite de mise à jour du firmware s’affiche ici uniquement pour les ecoMain locaux dont la version est inférieure à 139.

Les types de mesures locales pour ecoMain / ecoSub sont présentés ci-dessous. Pour les types de mesures ecoSolarMonitor, voir [ecoSolarMonitor](#solar-entities).

| Type de mesure | Signification | Sélection par défaut |
| --- | --- | --- |
| Énergie Active Directe | Énergie active cumulée dans le sens de la flèche du CT (Wh) | Oui |
| Énergie Active Inverse | Énergie active cumulée dans le sens opposé à la flèche du CT (Wh) | Oui |
| Énergie Réactive Directe | Énergie réactive directe cumulée (varh) | Non |
| Énergie Réactive Inverse | Énergie réactive inverse cumulée (varh) | Non |
| Énergie Apparente | Énergie apparente (VAh) | Non |
| Puissance Active | Puissance active instantanée (W) | Oui |
| Puissance Réactive | Puissance réactive (var) | Non |
| Puissance Apparente | Puissance apparente (VA) | Non |
| Tension | Tension (V) | Non |
| Courant | Courant (A) | Non |
| Facteur De Puissance | Rapport entre puissances active et apparente, sans unité | Non |
| Fréquence | Fréquence du réseau (Hz), ecoMain uniquement | Non |

Les tableaux d’entités précisent les phases, totaux et canaux disponibles. Pour ecoMain, le cloud propose seulement **Puissance Active** et **Énergie Active (Cumul Et Incrément Par Minute)**, sélectionnés par défaut. ecoPlug fournit des entités fixes pour l’interrupteur, la puissance active et l’énergie active cumulée.

<a id="solar-power"></a>

### Puissance optimisable de l’ecoSolarMonitor

La puissance optimisable indique de combien de watts la puissance réelle est inférieure à la valeur de comparaison. Le réglage par défaut est **Désactivé**. Cette fonction nécessite un ecoMain en local avec le firmware **140 ou ultérieur** et **ecoSolarMonitor** sélectionné.

La **puissance de référence** correspond à la puissance estimée corrigée à partir de l’historique de production. Elle indique la puissance normalement attendue dans les conditions actuelles.

| Méthode de calcul | Puissance optimisable | Étalonnage |
| --- | --- | --- |
| **Calcul direct** | Puissance estimée − puissance réelle | Aucun étalonnage ni historique nécessaire. |
| **Étalonnage automatique** | Puissance de référence − puissance réelle | Home Assistant tente un étalonnage à l’activation ou au rechargement de l’intégration et chaque jour à **00:10**, heure locale. À réglages d’historique inchangés, le résultat n’expire qu’après sept jours sans nouvel étalonnage réussi. |
| **Étalonnage manuel** | Puissance de référence − puissance réelle | Le résultat accepté ne change pas automatiquement et n’expire pas. La puissance de référence varie toujours avec l’estimation en temps réel. |

Les trois méthodes ramènent toute puissance réelle négative à **0 W**. Si la puissance réelle atteint ou dépasse la valeur de comparaison, la puissance optimisable est de **0 W**.

À 13:00, la puissance réelle est de 4 200 W. L’estimation de 6 000 W donne un écart de **1 800 W** en calcul direct. Avec une référence de 5 400 W, la courbe verte se termine à **1 200 W**. Le pic vers 10:00 correspond à une brève baisse de la production réelle.

> ![Dashboard comparing estimated, baseline, actual and optimizable power in watts](docs/images/ecomain-solar-power-comparison.jpg)

#### Configurer le calcul

1. Une fois l’ecoMain ajouté en local, cliquez sur **Configurer** à côté de son entrée. Dans **Types de mesures**, cochez **Puissance Estimée** et **Puissance Réelle** pour ecoSolarMonitor, puis enregistrez.
2. Sous **Action suivante**, choisissez **Puissance optimisable de l’ecoSolarMonitor** et validez. Sous **Méthode de calcul**, sélectionnez l’une des trois méthodes décrites ci-dessus.

> ![ecoSolarMonitor Optimizable Power selected under Next Action](docs/images/ecomain-configuration-actions.jpg)

---

> ![Direct Calculation selected with Current status still Off and history settings visible](docs/images/ecomain-solar-direct.jpg)

---

> ![Automatic Calibration selected while Current status still shows Off](docs/images/ecomain-solar-calibration.jpg)

Si vous venez d’activer les mesures de puissance, terminez la configuration pour que Home Assistant les enregistre. Un nouvel étalonnage nécessite généralement au moins trois jours de production exploitables. En attendant, choisissez **Calcul direct**.

Sous **Période d’historique**, choisissez le maximum du système ou une durée inférieure parmi **3, 7 ou 14 jours**. L’étalonnage utilise les puissances estimée et réelle du même intervalle de cinq minutes, avant minuit au début de la journée en cours, selon le fuseau horaire de Home Assistant.

Renseignez **Début** pour exclure les données antérieures. **Effacer le début à l’enregistrement** supprime cette limite. Toute modification de la période ou du début efface le résultat automatique et relance l’étalonnage. En mode manuel, elle s’applique au prochain étalonnage.

> ![History Period with 3 days, 7 days and the 10-day system maximum](docs/images/ecomain-solar-history-period.jpg)

#### Enregistrer les réglages ou prévisualiser un étalonnage manuel

- Choisissez **Enregistrer** et validez. En passant en mode manuel, vous conservez le résultat automatique s’il est encore valide. Sinon, vous retrouvez le dernier résultat manuel, s’il existe. Aucun historique n’est nécessaire pour conserver un résultat.
- Pour afficher un aperçu, sélectionnez **Étalonnage manuel**, choisissez **Lancer l’étalonnage** sous **Action**, puis validez. Vous pouvez le faire sans enregistrer au préalable. L’exemple utilise le maximum du système de **10 jours**.

> ![Manual Calibration with a 10-day history period and Run Calibration selected](docs/images/ecomain-solar-calibration-save.jpg)

Sans résultat antérieur, l’aperçu n’affiche que les nouvelles valeurs. L’aperçu ci-dessous provient d’un autre étalonnage sur **7 jours**. L’**Erreur typique** est la médiane des écarts absolus entre puissance de référence et puissance réelle. Sur les mêmes **6 jours valides**, elle est de **60 W** pour l’étalonnage actuel et de **12 W** pour le nouveau. Si la référence baisse fortement, vérifiez les ombrages et les limitations de puissance.

> ![Calibration Result with baseline changes of −120 W, −60 W and +60 W and Use This Result selected](docs/images/ecomain-solar-calibration-result.jpg)

Sélectionnez **Utiliser ce résultat** pour accepter le résultat ou **Retour** pour modifier les paramètres, puis validez. Si un nouvel essai échoue, votre choix précédent est conservé.

Après **Enregistrer** ou **Utiliser ce résultat**, la page **Configurer l'appareil** s’ouvre avec **Terminer** déjà sélectionné. Validez pour appliquer les modifications. **Annuler** laisse l’étalonnage actif inchangé.

> ![Finish selected in Setup Device](docs/images/ecomain-settings-finish.jpg)

#### Vérifier les mesures

Rouvrez les réglages pour vérifier la méthode active. L’étalonnage automatique ci-dessous repose sur **8 jours valides sur 10**. Son erreur typique de **24 W** porte sur une période différente de celle de l’aperçu manuel sur 7 jours.

Si vous modifiez les paramètres photovoltaïques ou les canaux de l’onduleur dans l’intégration, le champ **Début** prend la date et l’heure de la modification. L’étalonnage automatique reprend avec les nouvelles données. En mode manuel, le résultat reste actif et un message recommande un nouvel étalonnage.

> ![Automatic Calibration with 8 valid days out of 10, a 5,400 W baseline at 6,000 W estimated and 24 W typical error](docs/images/ecomain-solar-calibration-status.jpg)

Sur la fiche de l’**ecoSolarMonitor**, **Calcul direct** ajoute uniquement la puissance optimisable. Avec **Étalonnage automatique** ou **Étalonnage manuel**, la puissance de référence s’affiche aussi.

> ![All 14 device readings plus 5,400 W baseline power and 1,200 W optimizable power](docs/images/ecomain-solar-baseline-entities.jpg)

Si la puissance estimée ou réelle manque, les capteurs calculés sont **indisponibles**. L’étalonnage automatique ou manuel nécessite aussi un résultat valide. Si l’état indique **En attente d’un étalonnage manuel**, lancez l’étalonnage et acceptez le résultat.

### Transformer une mesure de puissance active ou supprimer une entité supplémentaire

Sous **Action suivante**, choisissez **Ajouter une entité de puissance active (signe inversé ou valeur absolue)**. Saisissez un nom, choisissez **Inverser** ou **Valeur absolue**, puis sélectionnez la source dans la liste déroulante et enregistrez.

> ![ecoMain: Absolute Value with main_l1_power_rt selected in the source dropdown](docs/images/ecomain-transform-source.jpg)

Pour supprimer une entité, choisissez **Supprimer une entité supplémentaire**, sélectionnez l’entité et validez avec **Continuer**. **Retour** ou **Annuler** efface la sélection en attente. Dans le menu, choisissez **Terminer** pour appliquer les changements.

> ![Remove Extra Entity dropdown listing L1 power magnitude](docs/images/ecomain-remove-entity.jpg)

### Entités de formule personnalisées

Les capteurs de formule apparaissent sous **ecoMain**. Les sources sont les mesures activées, à l’exclusion de la puissance de référence, de la puissance optimisable et des entités supplémentaires. La [puissance optimisable](#solar-power) intégrée ne nécessite aucune formule.

1. Activez les types de mesures nécessaires dans **Types de mesures**, puis choisissez **Ajouter une entité de formule**.
2. Dans **Paramètres de l’entité de formule**, indiquez un nom et choisissez **Type de résultat / unité**. Les choix dépendent des mesures activées.
3. Dans **Sélectionner les entités sources**, choisissez au moins une source. Les sources sont groupées par mesure et peuvent être combinées entre groupes.
4. Saisissez l’**Expression** avec les variables affichées (`a`, `b`, etc.). Vérifiez l’unité, sélectionnez **Enregistrer** et validez. De retour au menu, sélectionnez **Terminer** et validez.

Pour ecoSolarMonitor, les sources de formule sous **Puissance Active (W)** sont les puissances estimée et réelle. **Énergie Active (Cumulée, Wh)** regroupe le cumul d’énergie et les totaux d’hier et d’aujourd’hui, par exemple `solar_today_actual_energy (Wh)`. L’irradiance, la température du module, l’inclinaison et le ratio de performance ont leurs propres groupes.

Après la sélection des sources, vérifiez la correspondance des variables et saisissez à nouveau l’expression, même lors d’une modification. Pour un résultat sans unité, choisissez **Nombre (Sans Unité)**.

> ![ecoMain: Extra Entities with Add Formula Entity selected](docs/images/ecomain-formula-add.jpg)

---

> ![Formula Entity Settings with Solar power difference and Active Power (W)](docs/images/ecomain-formula-setup.jpg)

---

> ![ecoMain: Select Source Entities with estimated and actual ecoSolarMonitor power in W](docs/images/ecomain-solar-formula-sources.jpg)

---

> ![ecoMain: Custom formula max(a-b,0) with estimated power as a and actual power as b](docs/images/ecomain-formula-expression.jpg)

| Formule | Résultat pour deux mesures de puissance active |
| --- | --- |
| `max(a-b,0)` | a moins b, ramené à 0 si négatif |
| `(a+b)/2` | Puissance active moyenne de a et b |

- Opérations admises : `+`, `-`, `*`, `/`, parenthèses, `abs`, `min`, `max` et `round`.
- Avec **Modifier une entité de formule**, modifiez nom, sources ou expression. Créez une nouvelle entité pour changer le type ou l’unité du résultat.
- Avant de désactiver une mesure, changez les sources de la formule ou supprimez la formule avec **Supprimer une entité supplémentaire**.
- Des données manquantes ou une erreur de calcul rendent le résultat indisponible.

### Réglages d’installation (firmware local 139 ou ultérieur)

Cliquez sur **Configurer** à côté de l’entrée ecoMain locale. Les réglages d’installation figurent sous **Action suivante** sur la page **Configurer l'appareil**.

#### Configuration des canaux

1. Choisissez **Configuration des canaux** et validez. Sous **Appareil**, choisissez ecoMain ou un ecoSub sélectionné et en ligne. Laissez **Continuer** sélectionné et validez.
2. Développez **Canal 1** à **Canal 10** et réglez la **Phase** (**L1, L2 ou L3**). À partir du firmware 140, le champ **Transformateur de courant** (**30 A** ou **100 A**) s’affiche aussi.
3. Choisissez **Enregistrer**, puis **Terminer** au retour au menu.

> ![Meter selection for Channel Configuration](docs/images/ecomain-channel-device.jpg)

---

> ![ecoMain Channel 1 set to phase L1 with a 100 A current transformer](docs/images/ecomain-channel-configuration.jpg)

#### Configuration ecoSolarMonitor

Avec le firmware **140 ou ultérieur** et **ecoSolarMonitor** sélectionné, choisissez **Configuration ecoSolarMonitor** et validez.

1. Renseignez **Puissance maximale totale aux STC** en **W**, avec un entier.
2. Reportez le **Coefficient de température de Pmax** de la fiche technique du module en **%/°C**, avec trois décimales au maximum.
3. Pour **ecoMain** et chaque **ecoSub** affiché, cochez uniquement les canaux qui mesurent la sortie de l’onduleur, de **Canal 1** à **Canal 10**.
4. Une liste vide efface la sélection des canaux de ce compteur. Les compteurs non affichés conservent leurs réglages.
5. Choisissez **Enregistrer**, puis **Terminer** au retour au menu.

> ![ecoSolarMonitor set to 10,000 W and −0.35 %/°C with ecoMain channels 1–3 selected](docs/images/ecomain-solar-configuration.jpg)

> **Les réglages des canaux et de l’installation photovoltaïque prennent effet dès l’enregistrement. Les options Retour et Annuler ne rétablissent pas les valeurs précédentes.**

## Noms des entrées d’intégration

Home Assistant utilise par défaut les noms suivants pour les entrées enecess.

- **Local :** `ecoMain <serial> (Local)`
- **Cloud :** `ecoMain <serial> (Cloud)`
- **ecoPlug** — `ecoPlug (<nom d’utilisateur>)`

Par exemple : `ecoMain 12345678 (Local)` ou `ecoMain 12345678 (Cloud)`.

---

## Noms des entités et signification

Pour les automatisations, copiez l’identifiant complet depuis la fiche de l’entité dans Home Assistant. Il commence par `sensor.` pour les capteurs et par `switch.` pour les interrupteurs ecoPlug. Les entités supplémentaires portent le nom saisi lors de la configuration et peuvent être renommées.

### Points de mesure et noms

Les noms ecoMain / ecoSub combinent un préfixe de point de mesure et un suffixe de mesure :

| Point de mesure | Préfixe du nom | Disponibilité |
| --- | --- | --- |
| Phases ecoMain | `main_l1`, `main_l2`, `main_l3` | Local uniquement |
| Total triphasé ecoMain | `main_all` | Certaines mesures locales et cloud |
| Canaux ecoMain | `main_ch1` … `main_ch10` | Local et cloud |
| Canaux ecoSub sélectionnés | `sub1_ch1` … `sub3_ch10` | Dix par ecoSub sélectionné |

ecoSub n’a pas d’entités L1/L2/L3, total triphasé ou fréquence distinctes. « Canaux » désigne ci-dessous les dix canaux ecoMain et les dix de chaque ecoSub sélectionné.

### Catalogue complet des mesures locales (Modbus)

Les firmwares **136 à 138** prennent en charge la puissance active et l’énergie active directe et inverse. Ces trois mesures sont sélectionnées par défaut. À partir du firmware **139**, les douze mesures sont disponibles dans **Types de mesures**.

| Type de mesure | Suffixe / nom complet HA | Unité | Phases ecoMain | Total ecoMain | Canaux | Sélection par défaut |
| --- | --- | --- | --- | --- | --- | --- |
| Puissance Active | `power_rt` | W | ✓ | ✓ | ✓ | Oui |
| Énergie Active Directe | `energy_fwd_total` | Wh | ✓ | ✓ | ✓ | Oui |
| Énergie Active Inverse | `energy_rev_total` | Wh | ✓ | ✓ | ✓ | Oui |
| Énergie Réactive Directe | `reactive_energy_fwd_total` | varh | ✓ | ✓ | ✓ | Non |
| Énergie Réactive Inverse | `reactive_energy_rev_total` | varh | ✓ | ✓ | ✓ | Non |
| Énergie Apparente | `apparent_energy_total` | VAh | ✓ | ✓ | ✓ | Non |
| Puissance Apparente | `apparent_power_rt` | VA | ✓ | ✓ | ✓ | Non |
| Puissance Réactive | `reactive_power_rt` | var | ✓ | ✓ | ✓ | Non |
| Tension | `voltage_rt` | V | ✓ | — | ✓ | Non |
| Courant | `current_rt` | A | ✓ | — | ✓ | Non |
| Facteur De Puissance | `power_factor_rt` | Sans unité | ✓ | — | ✓ | Non |
| Fréquence | `main_frequency_rt` (nom complet) | Hz | — | — | — | Non ; un seul capteur ecoMain |

Les unités sont natives ; HA peut les convertir pour l’affichage selon vos réglages.

Exemples : `main_l1_power_rt` est la puissance active ecoMain sur L1, `main_all_reactive_power_rt` sa puissance réactive triphasée totale, `main_ch1_voltage_rt` la tension du canal 1 ecoMain et `sub1_ch1_reactive_energy_fwd_total` l’énergie réactive directe cumulée du canal 1 d’ecoSub 1.

#### Sens du transformateur de courant (CT)

La flèche du CT indique le sens direct. `energy_fwd_total` compte l’énergie active directe et `energy_rev_total` l’inverse ; l’énergie réactive distingue aussi les deux sens. `_rt` indique une valeur instantanée, `_total` une valeur cumulée.

<a id="solar-entities"></a>

### ecoSolarMonitor

ecoSolarMonitor appartient à l’ecoMain courant et fournit quatorze types de mesures. Les cinq premiers sont sélectionnés par défaut ; activez ceux d’hier/aujourd’hui et les autres selon vos besoins.

| Type de mesure | Nom de l’entité HA | Unité | Sélection par défaut |
| --- | --- | --- | --- |
| Irradiance | `solar_irradiance` | W/m² | Oui |
| Angle D’Inclinaison | `solar_tilt_angle` | ° | Oui |
| Température Du Module | `solar_module_temperature` | °C | Oui |
| Puissance Réelle | `solar_actual_power` | W | Oui |
| Puissance Estimée | `solar_estimated_power` | W | Oui |
| Ratio De Performance | `solar_performance_ratio` | % | Non |
| Énergie Réelle Cumulée | `solar_actual_energy` | Wh | Non |
| Énergie Estimée Cumulée | `solar_estimated_energy` | Wh | Non |
| Ratio De Performance D’Hier | `solar_yesterday_performance_ratio` | % | Non |
| Énergie Estimée D’Hier | `solar_yesterday_estimated_energy` | Wh | Non |
| Énergie Réelle D’Hier | `solar_yesterday_actual_energy` | Wh | Non |
| Ratio De Performance Du Jour | `solar_today_performance_ratio` | % | Non |
| Énergie Estimée Du Jour | `solar_today_estimated_energy` | Wh | Non |
| Énergie Réelle Du Jour | `solar_today_actual_energy` | Wh | Non |

L’énergie du jour recommence à s’accumuler chaque jour. L’énergie et le ratio de performance d’hier affichent les données de la veille.

> ![ecoSolarMonitor: All fourteen enabled readings with names and units](docs/images/ecomain-solar-entities-all.jpg)

Les trois [méthodes de calcul](#solar-power) ajoutent `solar_optimizable_power` (W) aux 14 mesures. Les modes **Étalonnage automatique** et **Étalonnage manuel** partagent le même capteur de puissance de référence `solar_baseline_power` (W).

### Catalogue complet des mesures cloud

**Puissance Active** et **Énergie Active (Cumul Et Incrément Par Minute)** sont sélectionnés par défaut. Ils concernent le total ecoMain et les canaux des appareils sélectionnés, sans mesures par phase.

| Type de mesure | Signification | Suffixe du nom HA | Unité |
| --- | --- | --- | --- |
| Puissance Active | Puissance active moyenne sur une minute | `power_avg_1m` | W |
| Énergie Active (Cumul Et Incrément Par Minute) | Incrément d’énergie active d’une minute | `energy_total_1m` | Wh |
| Énergie Active (Cumul Et Incrément Par Minute) | Estimation de l’énergie active cumulée | `energy_accumulated` | Wh |

Les totaux ecoMain sont par exemple `main_all_power_avg_1m`, `main_all_energy_total_1m` et `main_all_energy_accumulated`. Pour les canaux, remplacez le préfixe par `main_ch1` ou `sub1_ch1`.

Dans le tableau de bord Énergie, choisissez l’entité cumulée `energy_accumulated`, plutôt que l’incrément par minute `energy_total_1m`. Le cumul cloud est une estimation ; déconnexions ou redémarrages peuvent entraîner des écarts.

### Entités ecoPlug

Chaque ecoPlug fournit trois entités cloud fixes :

| Signification | Nom de l’entité HA | Unité |
| --- | --- | --- |
| Interrupteur de la prise | Utilise le nom de l’appareil | — |
| Puissance Active | `power_rt` | W |
| Énergie Active Cumulée | `energy_total` | kWh |

L’énergie ecoPlug utilise les kWh, celle d’ecoMain les Wh.

### Entités supplémentaires ecoMain

À configurer manuellement pour ecoMain local ou cloud :

| Opération | Sources et résultat |
| --- | --- |
| Inverser | Une source de puissance active ; résultat `-a` |
| Valeur absolue | Une source de puissance active ; résultat `abs(a)` |
| Somme | Somme de plusieurs sources du même type : puissance active ou énergie active cumulée |
| Moyenne | Moyenne de plusieurs sources du même type : puissance active ou énergie active cumulée |
| Formule personnalisée | Mesures activées et prises en charge ; combinaison de types possible, unités à vérifier |

Les types de résultats incluent puissance, énergie, tension, courant, facteur de puissance, fréquence et nombre sans unité. Choisissez un type et une unité adaptés au calcul. Voir « Entités de formule personnalisées » pour la configuration et la syntaxe.

---

## FAQ / Dépannage

### Q1 : ecoMain n’apparaît pas dans « Découverts »

Vérifiez qu’ecoMain et HA partagent le même sous-réseau / VLAN et que routeur et pare-feu autorisent multicast / mDNS entre les interfaces concernées. Sinon, utilisez **Configuration manuelle (local)** avec l’IP et le numéro de série.

### Q2 : Aucun appareil compatible trouvé

- **Local :** vérifiez alimentation et réseau local ; essayez **Configuration manuelle (local)** si la découverte échoue.
- Pour une connexion au cloud, vérifiez que l’ecoMain ou l’ecoPlug à ajouter est associé au compte utilisé dans l’application enecess.

### Q3 : Impossible de se connecter à l’appareil

Vérifiez l’adresse IP ou le nom d’hôte, le réseau et le pare-feu. Home Assistant doit pouvoir joindre l’appareil sur le **port TCP 502**. Si l’appareil redémarre, attendez la fin du redémarrage avant de réessayer. Si le firmware est antérieur à **136**, mettez-le à jour avec les outils officiels.

### Q4 : Quel firmware faut-il pour la connexion locale ?

Au minimum **136**. Le récapitulatif initial précise les autres mesures et fonctions d’installation. Mettez à jour avec les outils officiels enecess ou l’application ; contactez votre installateur ou l’assistance officielle si nécessaire.

### Q5 : Impossible de se connecter au service cloud

Vérifiez Internet et DNS sur Home Assistant. Si le cloud enecess est temporairement indisponible, réessayez plus tard.

### Q6 : Nom d'utilisateur ou mot de passe invalide

Utilisez les identifiants de l’application enecess et essayez d’abord de vous y connecter. Récupérez le compte ou réinitialisez le mot de passe dans l’application si nécessaire, puis renseignez-le dans l’intégration.

### Q7 : Cet appareil a déjà été configuré

Chaque ecoMain peut avoir une entrée locale et une entrée cloud. La découverte automatique et la configuration manuelle créent toutes deux une entrée locale. Pour ajouter des ecoPlug du même compte, cliquez sur **Configurer** à côté de l’entrée ecoPlug existante.

### Q8 : Que peut-on modifier après l’ajout ?

Pour ecoMain, vous pouvez modifier les ecoSub sélectionnés, les mesures et les entités supplémentaires. En local, avec un firmware compatible, vous pouvez aussi configurer les canaux et ecoSolarMonitor. Pour ecoPlug, vous pouvez ajouter ou retirer des prises du même compte.

### Q9 : Une entrée ne fonctionne plus après une mise à jour

Consultez les instructions de mise à jour dans les notes de version. Si Home Assistant demande une nouvelle authentification, utilisez le compte enecess associé à l’entrée existante.

### Q10 : Pourquoi manque-t-il des sous-appareils ou des canaux ?

Vérifiez alimentation et câblage. Dans **Configurer**, sélectionnez les appareils, activez les **Types de mesures** souhaités, puis **Terminer**.

La découverte locale détecte uniquement les appareils en ligne. Un appareil déjà sélectionné le reste hors ligne, mais ses capteurs deviennent indisponibles. Retirez les entités supplémentaires dépendantes avant de désélectionner un appareil ou une mesure.

### Q11 : Pourquoi des valeurs restent-elles nulles ou négatives ?

- **Sens du CT :** vérifiez la flèche par rapport au courant attendu ; un CT inversé peut produire une puissance négative ou une énergie inverse croissante.
- **Absence de charge :** sans consommation, puissance et variation d’énergie restent proches de zéro.
- Dans le cloud, ecoMain indique la puissance moyenne par minute. Les variations brèves peuvent être moins visibles.

`*_energy_fwd_total` désigne l’énergie directe cumulée, `*_energy_rev_total` l’énergie inverse cumulée.

### Q12 : Pourquoi n’y a-t-il pas d’entités L1/L2/L3 dans le cloud ?

Les mesures par phase sont uniquement locales. Le cloud fournit le total ecoMain et les canaux : puissance moyenne par minute, incréments d’énergie par minute et estimation du cumul. Les noms figurent dans le catalogue cloud ci-dessus.

### Q13 : À quelle fréquence les données sont-elles actualisées ?

En local, ecoMain est interrogé toutes les **5 secondes** par défaut. Sous **Intervalle d’interrogation Modbus**, choisissez **1, 5, 10, 30 ou 60 secondes**. Les données cloud d’ecoMain et d’ecoPlug s’actualisent environ toutes les **60 secondes**. ecoMain fournit la puissance moyenne et l’incrément d’énergie par minute. ecoPlug indique la puissance actuelle et l’énergie cumulée.

### Q14 : Comment les identifiants cloud sont-ils enregistrés ?

Les identifiants sont conservés dans la configuration de Home Assistant pour les connexions suivantes. Protégez HA et ses sauvegardes ; supprimez l’entrée si l’accès cloud n’est plus nécessaire.

---

## Assistance / Retours

Joignez à votre signalement les journaux HA, la méthode d’ajout (découverte locale / saisie locale / cloud), le modèle ecoMain / ecoSub, l’installation, le réseau et le message d’erreur exact affiché.
