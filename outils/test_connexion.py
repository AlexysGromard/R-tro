"""Teste la connexion d'une voiture à My Renault (jalon J0).

Lecture seule par défaut : liste les véhicules du compte et leurs dernières
données. Le klaxon et l'appel de phares ne partent qu'avec --klaxon ou
--phares, après confirmation.

Sécurité :
- l'identifiant et le mot de passe sont demandés au clavier, jamais en argument
  ni en variable d'environnement, et le mot de passe ne s'affiche pas ;
- rien n'est écrit sur le disque : ni identifiants, ni jetons ;
- les journaux détaillés de renault-api, qui contiennent les réponses
  complètes, restent coupés ;
- l'identifiant du véhicule (VIN) est masqué et la position arrondie à environ
  1 km, sauf avec --precis.

Usage :
    uv run outils/test_connexion.py
    uv run outils/test_connexion.py --phares
"""

import argparse
import asyncio
import getpass
import logging
import sys

import aiohttp
from renault_api.exceptions import RenaultException
from renault_api.gigya.exceptions import (
    InvalidCredentialsException,
    InvalidVerificationCodeException,
    PendingTwoFactorAuthenticationException,
)
from renault_api.renault_client import RenaultClient

# Données qu'on cherche à lire, avec leur méthode dans renault-api
DONNEES = {
    "cockpit": "get_cockpit",
    "location": "get_location",
    "lock-status": "get_lock_status",
    "battery-status": "get_battery_status",
    "hvac-status": "get_hvac_status",
    "pressure": "get_tyre_pressure",
    "res-state": "get_res_state",
}


def masquer(vin: str | None, precis: bool) -> str:
    if not vin:
        return "inconnu"
    return vin if precis else "•" * (len(vin) - 4) + vin[-4:]


def position(valeur: float | None, precis: bool) -> str:
    if valeur is None:
        return "inconnue"
    return f"{valeur:.6f}" if precis else f"{valeur:.2f}"


def erreur(exc: Exception) -> str:
    """Résumé court d'une erreur, sans le contenu de la réponse."""
    code = getattr(exc, "error_code", None)
    return f"{type(exc).__name__}{f' ({code})' if code else ''}"


async def connecter(client: RenaultClient) -> None:
    session = client.session
    login = input("Identifiant My Renault (e-mail) : ").strip()
    mot_de_passe = getpass.getpass("Mot de passe (non affiché) : ")
    try:
        await session.login(login, mot_de_passe)
    except PendingTwoFactorAuthenticationException:
        adresses = await session.get_two_factor_auth_emails()
        choix = adresses[0]
        if len(adresses) > 1:
            for i, adresse in enumerate(adresses, 1):
                print(f"  {i}. {adresse.obfuscated}")
            choix = adresses[int(input("Adresse pour recevoir le code : ")) - 1]
        await session.request_two_factor_auth_code(choix.id)
        print(f"Code envoyé à {choix.obfuscated}.")
        while True:
            try:
                # Ne pas mémoriser cet appareil : ce script ne garde rien
                await session.complete_two_factor_auth(
                    input("Code reçu par e-mail : ").strip(), remember_device=False
                )
                break
            except InvalidVerificationCodeException:
                print("Code incorrect, réessayez.")
    finally:
        del mot_de_passe


async def commander(vehicule, action: str) -> None:
    nom = {"klaxon": "faire klaxonner", "phares": "faire un appel de phares"}[action]
    print(f"\nLa voiture va vraiment {nom}.")
    if input('Tapez "oui" pour confirmer : ').strip().lower() != "oui":
        print("Commande annulée.")
        return
    try:
        await (vehicule.start_horn() if action == "klaxon" else vehicule.start_lights())
        print("Commande acceptée par Renault.")
    except RenaultException as exc:
        print(f"Commande refusée : {erreur(exc)}")


async def principal(args: argparse.Namespace) -> int:
    async with aiohttp.ClientSession() as web:
        client = RenaultClient(websession=web, locale=args.locale)
        try:
            await connecter(client)
        except InvalidCredentialsException:
            print("Identifiant ou mot de passe incorrect.")
            return 1
        print("Connexion réussie.\n")

        vehicules = []
        for compte in await client.get_api_accounts():
            try:
                vehicules += await compte.get_api_vehicles()
            except RenaultException:
                continue  # compte sans véhicule (par exemple MyDacia)
        if not vehicules:
            print("Aucun véhicule trouvé sur ce compte.")
            return 1

        for vehicule in vehicules:
            details = await vehicule.get_details()
            print(f"Véhicule : {details.get_model_label()} ({details.get_model_code()})")
            print(f"  VIN : {masquer(vehicule.vin, args.precis)}")
            print(f"  Énergie : {details.get_energy_code()}")
            disponibles = []
            for nom, methode in DONNEES.items():
                try:
                    donnees = await getattr(vehicule, methode)()
                except RenaultException as exc:
                    print(f"  {nom} : indisponible, {erreur(exc)}")
                    continue
                disponibles.append(nom)
                if nom == "cockpit":
                    print(f"  Kilométrage : {donnees.totalMileage} km")
                    print(f"  Carburant : {donnees.fuelQuantity} l, autonomie {donnees.fuelAutonomy} km")
                elif nom == "location":
                    print(
                        f"  Position : {position(donnees.gpsLatitude, args.precis)}, "
                        f"{position(donnees.gpsLongitude, args.precis)} "
                        f"(relevée le {donnees.lastUpdateTime})"
                    )
                else:
                    print(f"  {nom} : disponible")
            print(f"  Données disponibles : {', '.join(disponibles) or 'aucune'}")

        if args.klaxon or args.phares:
            if len(vehicules) > 1:
                print("\nPlusieurs véhicules : les commandes ne sont envoyées qu'avec un seul.")
                return 1
            if args.phares:
                await commander(vehicules[0], "phares")
            if args.klaxon:
                await commander(vehicules[0], "klaxon")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Teste la connexion d'une voiture à My Renault.")
    parser.add_argument("--locale", default="fr_FR", help="pays du compte My Renault (défaut : fr_FR)")
    parser.add_argument("--precis", action="store_true", help="affiche le VIN complet et la position exacte")
    parser.add_argument("--klaxon", action="store_true", help="fait klaxonner la voiture, après confirmation")
    parser.add_argument("--phares", action="store_true", help="fait un appel de phares, après confirmation")
    args = parser.parse_args()
    # Au niveau DEBUG, renault-api journalise les réponses complètes (VIN, position)
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger("renault_api").setLevel(logging.WARNING)
    try:
        return asyncio.run(principal(args))
    except KeyboardInterrupt:
        print("\nInterrompu.")
        return 130
    except RenaultException as exc:
        print(f"Erreur Renault : {erreur(exc)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
