"""KVv1 API calls for vault-tui"""

import sys
import json
import hvac
from hvac import exceptions

from vault_tui.auth import VaultAuth
from vault_tui.exceptions import MOUNT_NOT_FOUND
from vault_tui.indexer import Indexer
from vault_tui.logger import log

class Kv1:
    """class responsible for Vault interactions"""
    def __init__(self, env, path, mount):
        self.env = env
        self.path = path
        self.mount = mount
        self.history = []
        self.kv_version = None

        self.client = VaultAuth().get_client(self.env)

    def get_secret_list(self, selection):
        """Handle queries to Vault"""
        if selection.endswith('/'):
            try:
                results = self.get_paths(selection)
            except exceptions.Forbidden:
                return "Forbidden"
            except exceptions.InvalidPath:
                return MOUNT_NOT_FOUND
            if results is None:
                return MOUNT_NOT_FOUND
            try:
                key_list = results['data']['keys']
                return key_list
            except (TypeError, KeyError):
                log.error("Unexpected list response for path %s", selection)
                return MOUNT_NOT_FOUND
        else:
            try:
                value = self.client.read(selection)
                return json.dumps(value['data'], indent=4)
            except exceptions.Forbidden:
                return "Forbidden"
            except (exceptions.InvalidPath, TypeError):
                selection = selection.replace(self.mount, '', 1)
                value = self.client.secrets.kv.v2.read_secret_version(mount_point=self.mount, path=selection, raise_on_deleted_version=False)
                return json.dumps(value['data']['data'], indent=4)

    def get_paths(self, key):
        """mount selector based upon path request"""
        return self.client.list(path=key)

    def write_secret(self, path, secret):
        """write secret to vault"""
        try:
            edit_path = path.split('/',1)[1]
            self.client.secrets.kv.v1.create_or_update_secret(path=edit_path, secret=secret)
        except Exception as err:
            log.error("Error thrown writing edited secret to Vault. Error: %s", err)
            sys.exit(1)

    def delete_secret(self, secret):
        """delete secret from vault"""
        try:
            self.client.delete(secret)
        except Exception as err:
            log.error("Exception thrown while deleting secret: %s", err)

    def search_vault(self, query):
        """search vault cache if present"""
        search_results = []
        for k in Indexer.INDEX_CACHE:
            if query in k:
                search_results.append(k)
        return search_results
