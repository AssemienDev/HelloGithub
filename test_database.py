import pytest
from unittest.mock import MagicMock, patch
from database_logic import transfer_funds_db

from database_logic import add_account_db, delete_account_db, load_accounts_db


# Le 'mocker' est une "fixture" fournie par pytest-mock.
# Il simplifie la création de mocks.

def test_add_account_db(mocker):
    """
    Vérifie que la fonction add_account_db appelle bien la bonne commande SQL
    avec les bons paramètres, sans toucher à une vraie base de données.
    """
    # 1. Préparation du Mock : On simule psycopg2.connect
    mock_connect = mocker.patch('database_logic.psycopg2.connect')

    # 2. Appel de la fonction à tester
    add_account_db("John Doe", "john.doe@email.com", 100)

    # 3. Assertions : On vérifie ce qui s'est passé
    # A-t-on bien tenté de se connecter ?
    mock_connect.assert_called_once()

    # Récupérons le curseur simulé
    mock_cursor = mock_connect().__enter__().cursor().__enter__()

    # A-t-on exécuté la bonne commande SQL ?
    expected_sql = "INSERT INTO accounts (name, email, balance) VALUES (%s, %s, %s)"
    expected_params = ("John Doe", "john.doe@email.com", 100)
    mock_cursor.execute.assert_called_once_with(expected_sql, expected_params)


def test_delete_account_db(mocker):
    """Vérifie que la fonction delete_account_db exécute la bonne requête DELETE."""
    # 1. Préparation
    mock_connect = mocker.patch('database_logic.psycopg2.connect')

    # 2. Appel
    account_id_to_delete = 42
    delete_account_db(account_id_to_delete)

    # 3. Assertions
    mock_cursor = mock_connect().__enter__().cursor().__enter__()
    expected_sql = "DELETE FROM accounts WHERE id = %s"
    expected_params = (account_id_to_delete,)
    mock_cursor.execute.assert_called_once_with(expected_sql, expected_params)


def test_transfer_funds_db_success(mocker):
    """Teste un transfert de fonds réussi en vérifiant le gestionnaire de contexte."""
    mock_connect = mocker.patch('database_logic.psycopg2.connect')
    # On récupère le mock de la connexion pour vérifier ses méthodes
    mock_conn = mock_connect.return_value

    # Le mock du curseur doit toujours être configuré
    mock_cursor = mock_conn.cursor.return_value.__enter__.return_value
    mock_cursor.fetchone.return_value = (500,)  # Solde suffisant

    # On appelle la fonction
    transfer_funds_db(source_id=1, destination_id=2, amount=100)

    # --- NOUVELLES ASSERTIONS ---
    # On vérifie que le contexte a été utilisé
    mock_conn.__enter__.assert_called_once()

    # On vérifie que le contexte s'est terminé SANS erreur.
    # C'est la preuve indirecte et correcte que commit() aurait été appelé.
    mock_conn.__exit__.assert_called_once_with(None, None, None)

    # Les vérifications sur les requêtes SQL restent valides
    assert mock_cursor.execute.call_count == 3
    mock_cursor.execute.assert_any_call("UPDATE accounts SET balance = balance - %s WHERE id = %s", (100, 1))


def test_transfer_funds_insufficient_balance(mocker):
    """Teste l'échec d'un transfert en vérifiant le gestionnaire de contexte."""
    mock_connect = mocker.patch('database_logic.psycopg2.connect')
    mock_conn = mock_connect.return_value
    mock_cursor = mock_conn.cursor.return_value.__enter__.return_value

    mock_cursor.fetchone.return_value = (50,)  # Solde insuffisant

    # On s'attend toujours à ce que l'exception soit levée
    with pytest.raises(ValueError, match="Solde insuffisant"):
        transfer_funds_db(source_id=1, destination_id=2, amount=100)

    # --- NOUVELLES ASSERTIONS ---
    # On vérifie que le contexte a été utilisé
    mock_conn.__enter__.assert_called_once()

    # On vérifie que le contexte s'est terminé AVEC une erreur.
    # C'est la preuve que rollback() aurait été appelé.
    # On vérifie que le premier argument (type de l'exception) est bien ValueError.
    assert mock_conn.__exit__.call_args[0][0] is ValueError



