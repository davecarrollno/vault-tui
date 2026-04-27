"""indexer for vault-tui"""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
import hvac
from hvac import exceptions

from vault_tui.auth import VaultAuth
from vault_tui.logger import log


class Indexer:
    """Responsible for indexing Vault for searches"""
    indexer_status = 'Indexing'
    INDEX_CACHE = {}

    def __init__(self, env, status, mounts_to_index):
        self.env = env
        Indexer.indexer_status = status
        log.info(f"Indexer: Setting indexer to {status} for {env}")

        if Indexer.indexer_status == 'Disabled':
            log.info("Vault Client was started without indexing")
            return

        self.client = VaultAuth().get_client(self.env)

        for mount in mounts_to_index:
            log.info(f"Attempting to index %s", mount)
            threading.Thread(name=f'{mount}-indexer', target=self._indexer, args=(mount,),
                daemon=True).start()

    def _recurse(self, key):
        """recursively search vault"""
        secret_engine = key.split('/')[0]
        path = key.split('/', 1)[1]
        if key.endswith('/'):
            results = self.client.secrets.kv.v2.list_secrets(mount_point=secret_engine,
                path=path)
            key_list = results['data']['keys']
            for entry in key_list:
                self._recurse(key+entry)
        else:
            try:
                result = self.client.secrets.kv.v2.read_secret_version(mount_point=secret_engine,
                    path=path, raise_on_deleted_version=False)['data']
                secret = json.dumps(result['data'])
                Indexer.INDEX_CACHE[key] = secret
            except Exception as e:
                log.error(f"Exception thrown: %s", e)

    def _indexer(self, mount):
        """index keys in vault for faster searches"""
        threads = []
        top_level = []
        secrets_mount = self.client.secrets.kv.v2.list_secrets(mount_point=mount, path='/')
        top_level = secrets_mount['data']['keys']

        with ThreadPoolExecutor(max_workers=6) as executor:
            if top_level:
                for key in top_level:
                    threads.append(executor.submit(self._recurse, mount+key))

        Indexer.indexer_status = "Completed"
        log.info("Setting indexer_status to %s", Indexer.indexer_status)
